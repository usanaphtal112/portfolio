# Naphtal Usabyuwera’s portfolio

Django 5.0.6 renders the pages and the project catalog. The site uses Python 3.12, Django staticfiles, Bootstrap, CSS and plain JavaScript. Vercel builds the existing WSGI application and a static output directory. The public portfolio does not require database migrations or a Node build.

## Run locally in PowerShell

Open PowerShell and change to the repository root.

```powershell
Set-Location 'C:\Users\napht\Documents\Pro\portfolio'
```

For a fresh checkout, use [uv](https://docs.astral.sh/uv/) to create a virtual environment with pip. Skip creation if `.venv` already exists.

```powershell
if (-not (Test-Path .\.venv\Scripts\python.exe)) { uv venv --python 3.12 --seed .venv }
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Use the existing ignored `.env` file in the repository root or set its variables in the PowerShell session. The original settings read `SECRET_KEY`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `DEFAULT_FROM_EMAIL`, `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_ID`. Keep real credentials private. If you need to work without mail and chat credentials in a fresh checkout, create a local `.env` with the five integration variables above set to empty values (`NAME=` on separate lines). Generate a session-only secret with the following command.

```powershell
$env:SECRET_KEY = & .\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(56))"
```

Start the local server from the repository root.

```powershell
$env:DEBUG = 'True'
.\.venv\Scripts\python.exe manage.py check
.\.venv\Scripts\python.exe manage.py runserver 127.0.0.1:8000
```

Open [Home](http://127.0.0.1:8000/), [Work](http://127.0.0.1:8000/work/), [About](http://127.0.0.1:8000/aboutme/) or [Contact](http://127.0.0.1:8000/contact/me/). Stop your server with **Ctrl+C**. If port 8000 is busy, change the command and URLs to port 8001.

### Contact and chat

The public address and recipient for both contact forms are set by `CONTACT_EMAIL` in [settings.py](portfolio_project/settings.py). The forms send from the configured `DEFAULT_FROM_EMAIL` with the visitor’s address in Reply-To. Set the sender to an address authorized by the SMTP account. The chat widget uses Telegram and shows the public address if delivery fails.

The automated checks use an in-memory email backend and a simulated Telegram response. Submitting through the regular site with live credentials sends real messages. The existing chat reply sessions are held in server memory. A server restart or a request routed to another instance can interrupt replies.

## Publish or replace the one resume

1. Save your updated public resume as `C:\Users\napht\Documents\Pro\portfolio\static\documents\Naphtal-Usabyuwera-Resume.pdf`. Keep private applications outside this repository.
2. To update it, replace just that file with the same name and capitalization. Refresh the local page, then rebuild and deploy. `PUBLIC_RESUME` in [settings.py](portfolio_project/settings.py) is the only application setting for its location.
3. Check **View Resume** in the home introduction or the footer on other pages. It opens a new tab. **Download Resume** is in the navigation, including the mobile menu. Both actions use the same URL.
4. Check the local URL `http://127.0.0.1:8000/static/documents/Naphtal-Usabyuwera-Resume.pdf`. After deployment the public URL will be `https://naphtal-portfolio.vercel.app/static/documents/Naphtal-Usabyuwera-Resume.pdf`.

The actions disappear if the file is absent, unreadable or fails basic PDF header, trailer and cross-reference checks. These checks cannot validate the document’s content. Open the final PDF and review it before release. The project never generates a resume.

`/resume/` and the legacy `/static/documents/resume.pdf` redirect to the new file on Vercel when available. They return 404 while it is missing. Django’s development static handler intercepts the old static path, so it serves the same new bytes directly when available. Only the designated public filename is included. The upload named `USABYUWERA_Naphtal_Resume.pdf` is an unchanged local original excluded by `.gitignore`, `.vercelignore` and Django’s asset finder. Replacing that local original alone has no effect on the site. Never serve the source `static/` directory using a generic file server. Earlier deployments and repository history are separate from this release.

## Add or edit a project

Edit [portfolio/projects.json](portfolio/projects.json). This is the single live collection. The old root `projects.json` is preserved only as source material.

1. Duplicate an object, give it a unique lowercase hyphenated `slug` and update its `title`, `category`, `status`, one-sentence `summary` and two to four `tools`. The slug becomes `/work/<slug>/`. Keep published slugs stable for shared links.
2. Set `order` for All Work. Lower numbers come first. In `roles`, map each category to its numeric position there, for example `{"analytics": 2, "data-engineering": 1}`. Omit unrelated categories. Set `archive_only` to `true` for older work. The homepage uses the first four eligible entries for each selection. The archive shows every matching entry. Showcase displays the first four projects as illustrated stories and the remaining projects as a compact index. Index lists every match as a row. Each service links to its Work category.
3. Fill in `problem`, `contribution`, `decision`, `evidence` and `limitations`. Only include verified HTTPS `source`, `docs` and `demo` links. Omit unavailable links. For a different emphasis on the same project, see `emphasis` on EV Logistics. It changes the title and summary without duplicating the project.
4. Place a public-safe screenshot under `static/images/`. Set `image` to a relative path like `images/example.png`, add its native pixel `width`, `height` and descriptive `alt`, and choose a `visual` class. Use `tasks` for a standard screenshot. To update a screenshot, replace the file and correct those dimensions and the alt text. The asset finder picks up image entries automatically. For a project without an image, copy the `diagram` format from the Ubuntu lab, set `diagram_title` and enter the actual workflow steps.
5. Optionally set `artwork` to a transparent 680 × 400 illustration under `static/`, for example `images/work/fleet.svg`. The showcase uses that illustration and the full case study keeps its original screenshot or diagram.
6. Django’s development server reloads the project catalog when you save. Restart manually if you use `--noreload`. Run the checks below and review Showcase, Index, the detail URL and the filtered URLs. Do not add client materials without permission.

| Category | Local URL |
| --- | --- |
| All Work | [Archive](http://127.0.0.1:8000/work/) |
| Data Analytics | [Fleet dashboard](http://127.0.0.1:8000/?role=analytics#work) |
| Data Engineering | [EV pipeline](http://127.0.0.1:8000/?role=data-engineering#work) |
| AI & Machine Learning | [ML work](http://127.0.0.1:8000/?role=ml#work) |
| Software Engineering | [Software](http://127.0.0.1:8000/?role=backend#work) |
| DevOps & MLOps | [Labs and orchestration](http://127.0.0.1:8000/?role=ops#work) |

Use the same parameters on `/work/`. Add `&layout=list` before `#work` for a list. A direct [case study URL](http://127.0.0.1:8000/work/ev-logistics/) can be shared or opened directly. From either view, opening a project displays a full-screen case study. Use Back to work, Escape or browser Back to return to your place.

## Checks and build

Run from the root with the local secret set. Use a second PowerShell session if the server is running. The `--clear` step rebuilds only the generated `staticfiles_build/static` directory.

```powershell
.\.venv\Scripts\python.exe manage.py check
.\.venv\Scripts\python.exe manage.py test
.\.venv\Scripts\python.exe manage.py collectstatic --noinput --clear
Get-ChildItem .\staticfiles_build\static -Filter *.pdf -Recurse
```

With a valid resume, the output should contain only `staticfiles_build/static/documents/Naphtal-Usabyuwera-Resume.pdf`. For optional browser and lint checks, install the development tools into the virtual environment. The browser script uses installed Chrome and starts its own loopback server with simulated email and Telegram delivery. It checks 360, 390, 768, 1280 and 1440 px, both layouts, navigation, history, case studies, service links, the contact form, chat and resume behavior.

```powershell
.\.venv\Scripts\python.exe -m pip install playwright black==23.11.0 flake8==6.1.0
.\.venv\Scripts\python.exe -m scripts.check_browser
.\.venv\Scripts\python.exe -m black --check portfolio portfolio_project scripts
.\.venv\Scripts\python.exe -m flake8 --select=F401 portfolio portfolio_project scripts
node --check static/js/projects.js
node --check static/js/site.js
node --check static/js/chat.js
```

## Vercel preview, production and rollback

Keep the repository root as the Vercel root. `vercel.json` maps static assets to the output of `build_files.sh` and application requests to `portfolio_project/wsgi.py`. The build uses pip and Django static collection. Do not upload `.env`, the virtual environment, or a local build directory.

1. In the existing Vercel project, check **Settings → Environment Variables** for Preview and Production. Set a strong stable `SECRET_KEY`, `DEBUG=False` and the SMTP variables above. Retain the existing Telegram settings. For production set `BASE_URL=https://naphtal-portfolio.vercel.app`. Leave Vercel system environment variables enabled. Vercel supplies the HTTPS redirect and HSTS. Local Django deployment checks can flag those edge controls.
2. With Node.js and npm installed, [link the existing project](https://vercel.com/docs/cli/link). Select the account and project serving `naphtal-portfolio.vercel.app`. Record the current production deployment URL for rollback. Create a [preview deployment](https://vercel.com/docs/cli/deploy) from the reviewed working directory.

```powershell
npx vercel@latest login
npx vercel@latest link
npx vercel@latest deploy
```

3. Open the preview URL printed by the CLI. Check all six categories, a shared link, both resume actions or their absence, the legacy PDF path, mobile navigation and invalid contact input. Verify that public images load and the downloaded PDF is the intended document. Check the environment before any real form submission.
4. When ready, run the production command from the same unchanged directory. Repeat the checks on [the production site](https://naphtal-portfolio.vercel.app/). If Git integration already deployed the same change to production, skip this command.

```powershell
npx vercel@latest deploy --prod
```

5. If needed, [roll back](https://vercel.com/docs/cli/rollback) to the recorded previous production deployment. Review the target before confirming. A previous deployment may include the old PDF.

```powershell
$previous = Read-Host 'Previous production deployment URL'
npx vercel@latest rollback $previous
npx vercel@latest rollback status
```
