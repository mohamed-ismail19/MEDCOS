# Put MEDOCS online (Render, free demo)

1. Create a free GitHub account and a new **private** repository called `medocs`.
2. Upload the project folder to it (GitHub Desktop, or `git init`, `git add .`, `git commit`, `git push`).
   Do not upload `venv/`, `.env` or `uploads/` (the `.gitignore` below covers them).
3. Go to https://render.com, sign up with GitHub, choose **New > Blueprint**, and pick the repository.
   Render reads `render.yaml`, builds the Dockerfile (installs Tesseract + Python packages, about 5-10 minutes)
   and gives you a link like `https://medocs.onrender.com`.
4. Open the link. The first start creates the demo data by itself (8 patients, 19 documents).
5. Log in with the demo accounts from the README.

Notes
- The free plan sleeps when idle (first visit after a pause takes about a minute) and the database and uploads
  reset on every restart. For a demo that is fine because the data is synthetic and is rebuilt automatically.
- For permanent data use a paid plan with a persistent disk, or set `DATABASE_URL` to a PostgreSQL database.
- The demo passwords are public. Only synthetic data should ever be on this site. Change them if you add real users.
- `SECRET_KEY` is generated for you by `render.yaml` (long, random).
- Test the image locally first (optional, needs Docker): `docker build -t medocs .` then `docker run -p 8000:8000 -e PORT=8000 medocs`
