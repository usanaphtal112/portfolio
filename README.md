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

## Post a profile status

1. Start Django locally as above. Click **+** on the portrait or open the [local editor](http://127.0.0.1:8000/status/editor/). Only a direct loopback connection with `DEBUG=True` can reach the editor. It is disabled on Vercel.
2. On the first visit, Django creates a private `.status-editor-key` file in the repository root. Open that file locally in your text editor, paste the key into **Owner key** and select **Unlock editor**. Keep it private. Git and Vercel ignore this file. Anyone who has access to your local files or an unlocked browser can edit locally.
3. Select a project to reuse its title, summary, image and link. Or select **Personal update** and write a title or message. Optional JPEG, PNG and WebP photos up to 3 MB replace the project image. Only upload material safe to publish, including any embedded photo metadata.
4. Choose **24 hours** or **Until I remove it**. A timed update expires 24 hours after its last local save, even if deployment happens later. Choose **Save status**. Open the portrait to preview. Visitors see the newest save first. The ring fades as they view each update on that browser. It disappears when no updates are active.
5. Use **Edit** or **Remove** to make changes, then **Lock editor**. To rotate the key, remove the local key file and reopen the editor. Django generates a new key and previous sign-ins stop working.
6. Publish the changes to `portfolio/statuses.json` and any additions or removals in `portfolio/status_media/` through your usual Git and Vercel deployment. The first deployment also needs the new Django, template and static files. Expiry hides an update on the site. It does not erase Git history or older deployments. Remove expired entries in the editor to clean up local copies.

## Contact and chat

The public address and recipient for both contact forms are set by `CONTACT_EMAIL` in [settings.py](portfolio_project/settings.py). The forms send from the configured `DEFAULT_FROM_EMAIL` with the visitor’s address in Reply-To. Set the sender to an address authorized by the SMTP account. The chat widget includes a direct email link if chat is unavailable.

- The first message sends one Telegram notification with a private reply link. It omits the message text. Open that link for the entire exchange. Anyone with the link can reply as you, so keep it private. Set `BASE_URL` to the origin serving the portfolio so the link opens the right site.
- The visitor can minimize the chat and reopen it in the same browser. A dot on the chat button indicates a new reply while minimized. A temporary HTTP-only cookie identifies the conversation. Neither side saves a transcript to browser storage.
- Each message resets a two-hour inactivity timer, set by `IDLE_HOURS` in [portfolio/chat.py](portfolio/chat.py). Reading messages does not extend the timer. Either person can select **End chat** and confirm **End for both**. The server discards the conversation when it ends or expires. Starting a new chat sends a fresh link.
- Messages live in the memory of a single Django process. A restart, redeployment or request routed to another Vercel instance can interrupt the chat before the countdown ends. There is no shared database or persistent archive.

Automated tests simulate Telegram and email. Using the regular site with live credentials sends real notifications.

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
2. Set `order` to choose the display order. Lower numbers come first. Home shows the first four projects that do not have `archive_only` set to `true`. The Work page includes all projects. The category is a descriptive label. Service links in [services.html](templates/pages/services.html) point to individual case studies.
3. Fill in `problem`, `contribution`, `decision`, `evidence` and `limitations`. Only include verified HTTPS `source`, `docs` and `demo` links. Omit unavailable links.
4. Place a public-safe screenshot under `static/images/`. Set `image` to a relative path like `images/example.png`, add its native pixel `width`, `height` and descriptive `alt`, and choose a `visual` class. Use `tasks` for a standard screenshot. To update a screenshot, replace the file and correct those dimensions and the alt text. The asset finder picks up image entries automatically. For a project without an image, copy the `diagram` format from the Ubuntu lab, set `diagram_title` and enter the actual workflow steps.
5. Optionally set `artwork` to a transparent 680 × 400 illustration under `static/`, for example `images/work/fleet.svg`. The showcase uses that illustration and the full case study keeps its original screenshot or diagram.
6. Django’s development server reloads the project catalog when you save. Restart manually if you use `--noreload`. Run the checks below and review both layouts and the detail URL. Do not add client materials without permission.

[Showcase](http://127.0.0.1:8000/work/) illustrates the first four projects, followed by shorter entries. [Index](http://127.0.0.1:8000/work/?layout=list) displays the same collection as a compact list. A direct [case study URL](http://127.0.0.1:8000/work/ev-logistics/) can be shared or opened directly. From either view, opening a project displays a full-screen case study. Use Back to work, Escape or browser Back to return to your place.

## Checks and build

Run from the root with the local secret set. Use a second PowerShell session if the server is running. The `--clear` step rebuilds only the generated `staticfiles_build/static` directory.

```powershell
.\.venv\Scripts\python.exe manage.py check
.\.venv\Scripts\python.exe manage.py test
.\.venv\Scripts\python.exe manage.py collectstatic --noinput --clear
Get-ChildItem .\staticfiles_build\static -Filter *.pdf -Recurse
```

With a valid resume, the output should contain only `staticfiles_build/static/documents/Naphtal-Usabyuwera-Resume.pdf`.

The Django tests exercise editor permissions, status creation, editing, removal, photo delivery and expiry using temporary files. To check the interface, open the portrait on desktop and mobile, pause a status, switch slides and follow a project link. Check the mobile chat button at the bottom right. Confirm that the Vercel preview has no editor button and returns 404 for `/status/editor/`.

## Vercel preview, production and rollback

Keep the repository root as the Vercel root. For the existing Git integration, push your reviewed changes to a preview branch, verify the preview, then merge into the configured production branch when ready. No Node build or database migration is needed to publish statuses. The CLI instructions below are optional.

`vercel.json` maps static assets to the output of `build_files.sh` and application requests to `portfolio_project/wsgi.py`. The build uses pip and Django static collection. Do not upload `.env`, `.status-editor-key`, the virtual environment, or a local build directory.

1. In the existing Vercel project, check **Settings → Environment Variables** for Preview and Production. Set a strong stable `SECRET_KEY`, `DEBUG=False` and the SMTP variables above. Retain the existing Telegram settings. For production set `BASE_URL=https://naphtal-portfolio.vercel.app`. Leave Vercel system environment variables enabled. Vercel supplies the HTTPS redirect and HSTS. Local Django deployment checks can flag those edge controls.
2. With Node.js and npm installed, [link the existing project](https://vercel.com/docs/cli/link). Select the account and project serving `naphtal-portfolio.vercel.app`. Record the current production deployment URL for rollback. Create a [preview deployment](https://vercel.com/docs/cli/deploy) from the reviewed working directory.

```powershell
npx vercel@latest login
npx vercel@latest link
npx vercel@latest deploy
```

3. Open the preview URL printed by the CLI. Check both Work layouts, the service links, a shared case study, both resume actions or their absence, the legacy PDF path, mobile navigation and invalid contact input. Verify that public images load and the downloaded PDF is the intended document. Check the environment before any real form submission.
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
