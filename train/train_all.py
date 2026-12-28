"""Train the three MEDOCS models on synthetic documents and report honest held-out numbers.

    python -m train.train_all            # evaluate (train L0-L3, test L4-L5), then final fit on all layouts
"""
import json
import time
from pathlib import Path

import joblib
import numpy as np
import sklearn_crfsuite
from sklearn.feature_extraction import FeatureHasher
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline

from backend.services import extractor, ml
from train import gen

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "models"
N = 220            # documents per layout


def bio(doc):
    toks = ml.tokenize(doc["text"])
    labels = ["O"] * len(toks)
    for s, e, fld in doc["spans"]:
        first = True
        for i, t in enumerate(toks):
            if t["start"] < e and t["end"] > s:
                labels[i] = ("B-" if first else "I-") + fld
                first = False
    return toks, labels


def fit_tagger(docs, path=None):
    X, y = [], []
    for d in docs:
        toks, labs = bio(d)
        X.append([ml.token_features(toks, i) for i in range(len(toks))])
        y.append(labs)
    crf = sklearn_crfsuite.CRF(algorithm="lbfgs", c1=0.05, c2=0.05, max_iterations=120, all_possible_transitions=True, model_filename=str(path) if path else None)
    crf.fit(X, y)
    return crf


def ranker_data(docs):
    rows, ys = [], []
    for d in docs:
        lines = [ln for ln in d["text"].split("\n")]
        idx = [i for i, ln in enumerate(lines) if ln.strip()]
        ne = [lines[i].strip() for i in idx]
        pos = {i: k for k, i in enumerate(idx)}
        for q, gold in d["qa"]:
            g = {pos[i] for i in gold if i in pos}
            for k, ln in enumerate(ne):
                rows.append(ml.pair_features(q, ln, k, len(ne), d["doc_type"]))
                ys.append(int(k in g))
    return rows, ys


def fit_ranker(docs):
    rows, ys = ranker_data(docs)
    h = FeatureHasher(n_features=2 ** 18)
    lr = LogisticRegression(max_iter=400, C=4.0, class_weight="balanced")
    lr.fit(h.transform(rows), ys)
    return {"hasher": h, "lr": lr}


def top1_and_recall(model, docs):
    hit = tot = rec_hit = rec_tot = 0
    for d in docs:
        lines = d["text"].split("\n")
        idx = [i for i, ln in enumerate(lines) if ln.strip()]
        ne = [lines[i].strip() for i in idx]
        pos = {i: k for k, i in enumerate(idx)}
        for q, gold in d["qa"]:
            g = {pos[i] for i in gold if i in pos}
            X = model["hasher"].transform([ml.pair_features(q, ln, k, len(ne), d["doc_type"]) for k, ln in enumerate(ne)])
            p = model["lr"].predict_proba(X)[:, 1]
            tot += 1
            hit += int(int(p.argmax()) in g)
            keep = {k for k in range(len(ne)) if p[k] >= .5}
            rec_tot += len(g)
            rec_hit += len(keep & g)
    return hit / tot, rec_hit / max(rec_tot, 1)


def field_scores(docs, predict):
    """per-field exact accuracy over fields that really are in the document (present in gold)."""
    ok, tot = {}, {}
    for d in docs:
        pred = predict(d["text"])
        for f, g in d["gold"].items():
            tot[f] = tot.get(f, 0) + 1
            v = pred.get(f)
            if f == "phone" and v:
                v = str(v).replace(" ", "").replace("-", "").replace("+91", "")
            if f in ("full_name", "doctor", "address", "subject", "department") and v:
                v = str(v)
                g = str(g)
                good = v.lower().replace("dr. ", "").replace("dr ", "") == g.lower() or v.lower() == g.lower()
            else:
                good = str(v) == str(g)
            ok[f] = ok.get(f, 0) + int(good)
    return {f: ok[f] / tot[f] for f in tot}


def _with_models(models, fn):
    """run fn with exactly these models active (None = rules only)."""
    saved = dict(ml._cache)
    ml._cache.clear()
    ml._cache.update(models or {"doc_type": None, "tagger": None, "answer": None})
    try:
        return fn()
    finally:
        ml._cache.clear()
        ml._cache.update(saved)


def rules_predict(text):
    def go():
        fields, _, _ = extractor.extract_fields(text)
        return {k: v["value"] for k, v in fields.items()}
    return _with_models(None, go)


def make_trained_predict(crf):
    def pred(text):
        toks = ml.tokenize(text)
        feats = [ml.token_features(toks, i) for i in range(len(toks))]
        tags = crf.predict_single(feats) if feats else []
        out, i = {}, 0
        while i < len(tags):
            if tags[i] != "O":
                f = tags[i][2:]
                j = i
                while j + 1 < len(tags) and tags[j + 1] == "I-" + f:
                    j += 1
                if f not in out:
                    v = ml._norm(f, text[toks[i]["start"]:toks[j]["end"]].strip(" ,;:|"))
                    if v not in (None, ""):
                        out[f] = v
                i = j + 1
            else:
                i += 1
        return out
    return pred


def main():
    t0 = time.time()
    train_docs = gen.make_dataset(N, gen.TRAIN_LAYOUTS, 11)
    test_docs = gen.make_dataset(N // 2, gen.TEST_LAYOUTS, 99)
    print(f"train docs {len(train_docs)}  held-out docs {len(test_docs)}")

    # ---- 1. classifier
    def clf():
        return make_pipeline(TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, min_df=2), LogisticRegression(max_iter=600, C=8.0))
    c = clf().fit([d["text"] for d in train_docs], [d["doc_type"] for d in train_docs])
    acc_clf = float(np.mean(c.predict([d["text"] for d in test_docs]) == np.array([d["doc_type"] for d in test_docs])))
    rule_clf = float(np.mean([_with_models(None, lambda d=d: extractor.extract_fields(d["text"])[0].get("doc_type", {}).get("value")) == d["doc_type"] for d in test_docs]))
    print(f"doc type  : rules {rule_clf:.3f}   trained {acc_clf:.3f}")

    # ---- 2. tagger
    crf = fit_tagger(train_docs)
    s_rules = field_scores(test_docs, rules_predict)
    s_tag = field_scores(test_docs, make_trained_predict(crf))

    def combined(text):   # what the app really does: rules first, trained models fill gaps / fix weak values
        def go():
            fields, _, _ = extractor.extract_fields(text)
            return {k: v["value"] for k, v in fields.items()}
        return _with_models({"doc_type": c, "tagger": crf, "answer": None}, go)
    s_comb = field_scores(test_docs, combined)
    print(f"{'field':12} rules  trained  combined")
    for f in ml.TAGGED_FIELDS:
        if f in s_rules:
            print(f"{f:12} {s_rules[f]:.2f}   {s_tag.get(f, 0):.2f}     {s_comb.get(f, 0):.2f}")
    mean = lambda s: float(np.mean([s[f] for f in s if f in ml.TAGGED_FIELDS]))
    print(f"{'mean':12} {mean(s_rules):.2f}   {mean(s_tag):.2f}     {mean(s_comb):.2f}")

    # ---- 3. ranker
    rk = fit_ranker(train_docs)
    top1, rec = top1_and_recall(rk, test_docs)
    print(f"answer ranker: top-1 line correct {top1:.3f}, recall of answer lines {rec:.3f}")

    # ---- final fit on all six layouts
    all_docs = gen.make_dataset(N, range(6), 7)
    OUT.mkdir(exist_ok=True)
    clf_final = clf().fit([d["text"] for d in all_docs], [d["doc_type"] for d in all_docs])
    joblib.dump(clf_final, OUT / "doc_type.joblib", compress=3)
    fit_tagger(all_docs, OUT / "field_tagger.crfsuite")
    joblib.dump(fit_ranker(all_docs), OUT / "answer_ranker.joblib", compress=3)

    report = {"trained_on": f"{len(all_docs)} synthetic documents, 6 layouts, 7 document types",
              "held_out_test": f"{len(test_docs)} documents in 2 layouts never seen in training",
              "doc_type_accuracy": {"rules": round(rule_clf, 3), "trained": round(acc_clf, 3)},
              "field_accuracy_mean": {"rules": round(mean(s_rules), 3), "trained": round(mean(s_tag), 3), "combined": round(mean(s_comb), 3)},
              "field_accuracy": {f: {"rules": round(s_rules[f], 3), "trained": round(s_tag.get(f, 0), 3), "combined": round(s_comb.get(f, 0), 3)} for f in s_rules if f in ml.TAGGED_FIELDS},
              "answer_top1": round(top1, 3), "answer_line_recall": round(rec, 3), "seconds": round(time.time() - t0)}
    (OUT / "report.json").write_text(json.dumps(report, indent=2))
    print("saved models ->", OUT, f"({report['seconds']}s)")


if __name__ == "__main__":
    main()
