## OERP Careers

Candidate job portal for ERPNext / HRMS v16: a React app at `/careers` on
top of the HRMS recruitment doctypes (Job Opening, Job Applicant,
Interview, Interview Feedback, Job Offer, Employee).

Candidates register, keep one profile (CV, ID, skills, experience,
education), apply for published openings, answer interview slots, read
shared feedback, accept or decline offers and send joining details. HR
works in the desk as usual, with a few extra buttons.

### What the app adds

- **Portal** (`careers/`, React 19 + Vite + Tailwind 4, served from
  `www/careers.html`): dashboard, openings, apply, applications,
  interviews, feedback, offers, profile, account.
- **Portal branding** (Candidate Portal Settings, sections Portal Branding
  and Portal Footer; shows on the next page load, no build needed):
  - Logo (default: the site theme's logo) and its height, 24 to 96 px
    (default 36); on phones at most 40 px.
  - Brand colour for buttons, links and highlights (default blue). Lighter
    shades are derived from it; button text turns dark when the colour is
    too light for white text, and links are darkened until readable.
  - Banner image behind the public Job Openings heading and beside the
    sign in / register forms, under a dark shade so the text stays white
    and readable. Logo and banner must be public files.
  - Footer on every page: text (`{year}` becomes the current year),
    address, email, phone, website, privacy policy link, and LinkedIn,
    Facebook, Instagram, X and YouTube links. Links must start with
    http:// or https://; empty fields are hidden.
- **Doctypes**: Candidate Profile (with skills, experience, education,
  onboarding documents), Candidate Portal Settings (single), Job Opening
  Skill, Candidate Onboarding Document.
- **Custom fields** (fixtures, module "OERP Careers"):
  - Job Opening: work mode, experience level and minimum, shortlist
    limit, minimum ATS score, required skills.
  - Job Applicant: stage, profile link, ATS score and breakdown,
    shortlisted, selected.
  - Interview: mode, meeting link, venue, instructions, candidate
    response and reschedule request, shared feedback.
  - Job Offer: CTC, joining date, valid till, department, branch,
    employment type, candidate remarks, linked Employee.
- **ATS score** (`ats.py`): 0 to 100 against the job opening, from four
  parts with weights in Candidate Portal Settings (default 45 / 30 / 10 / 15):
  - Skills: the Required Skills (Must Have counts double) found in the CV
    and profile; a skill rated Beginner counts 60%, Intermediate or not
    rated 85%, Advanced, Expert or used in the work history in full.
  - Experience: against the opening's minimum, or the lower end of its
    Experience Level (Entry 0, Mid 2, Senior 5, Lead / Manager 8 years).
    Total years count once, years in related jobs (title in the same field,
    or the job names the opening's skills) twice. Lead / Manager openings
    also look for a lead or manager title.
  - Education: the lowest qualification the job description asks for and
    its field ("B.E. / B.Tech in Chemical Engineering"); left out when the
    description names none.
  - CV and profile: the CV can be read and has contact details, dated work
    history, education and skills; the profile has a summary and every job
    described.
  The breakdown on the Job Applicant also shows salary against the range,
  location and notice period, which are not scored. No AI and no data
  leaves the server. After changing the rules or the weights:
  `bench --site <site> execute oerp_careers.ats.rescore_all`.
- **Report**: Candidate Ranking.
- **Notifications**: seven `Careers: ...` email notifications, created on
  install and migrate. Candidate emails go only to applicants who applied
  on the portal.
- **Job Offer**: class override (`overrides.CareersJobOffer`), offer
  letter print format "Candidate Offer Letter", Employee created
  automatically when the candidate submits joining details (a setting).
- **Job Description Assistant** (`jd_assist.py`, optional, off by
  default): a Generate Job Details button on Job Opening. HR types the
  title and a few points; a free AI model on your own server (Ollama)
  drafts the description, skills, experience level and minimum years. HR
  reviews and edits the draft in a dialog before it goes into the form.
  Nothing is sent outside. See "AI job descriptions" below.
- **CV autofill** (`cv_parse.py`, on by default): after a candidate
  uploads a CV, the portal reads it and shows the details it found (name,
  phone, links, city, skills, work history, education) in a preview. The
  candidate corrects and unticks what is wrong, then saves; nothing goes
  into the profile before that. Rules only, no AI, nothing sent outside.
  Scanned PDF CVs are read with Tesseract OCR when it is installed. See
  "CV autofill and scanned CVs" below.
- **Access**: registration gives the Candidate role; candidates are kept
  out of the desk (`access.enforce_candidate_access`). `/jobs` redirects
  to `/careers/openings`.

### Install

Install does not load any sample data (see Sample data below).

```bash
bench get-app <path-or-repo-of-oerp_careers>
bench --site <site> execute oerp_careers.preflight.run   # read-only check
bench --site <site> install-app oerp_careers
bench build --app oerp_careers
```

The pre-install check (`preflight.py`) changes nothing. It lists what on
that site can clash with the app: custom fields with the same name,
fields with the same label, another app's Job Offer override, extra
mandatory fields on User, Job Applicant or Employee, Employee naming by
Employee Number, workflows, an existing Candidate role, other apps' hooks
and server scripts on the same doctypes, and whether emails will go out.

`install-app` runs the same check first and stops before writing anything
when one of the app's custom fields would replace a field the site
already has. Without that, Frappe's fixture import replaces it silently,
and uninstalling the app later would delete it.

Install creates the custom fields (fixtures), the Candidate role, the
portal settings defaults and the seven notifications. Every
`bench migrate` re-imports the custom fields, so changes made to them
with Customize Form are overwritten. Settings and notifications are
created only when missing, so HR's edits to them are kept.

`bench build` runs this app's `build` script, which builds the React app
into `oerp_careers/public/careers` and copies the entry page to
`www/careers.html`. The build output is not in git, so every bench needs
this step (Node and yarn). After install, set up an outgoing Email
Account, or no careers emails are sent.

Restart the bench after install so the worker and scheduler pick up the
new hooks.

### AI job descriptions (optional)

The assistant needs Ollama (free, open source, MIT licence) and an open
model on a server the bench can reach. Nothing is sent to an outside
service, and there is no subscription or trial.

```bash
curl -fsSL https://ollama.com/install.sh | sh   # on the AI server, needs sudo
ollama pull qwen3:4b                            # about 2.5 GB, Apache 2.0 licence
```

Then in Candidate Portal Settings, section Job Description Assistant:
tick Enable, set the server URL (`http://localhost:11434` when Ollama
runs on the bench server), save, and press Test Connection.

- Memory: a 4B model needs roughly 4 to 5 GB of free RAM; an 8B model
  is safer with 16 GB. These are published estimates, not measurements.
- Without a graphics card a draft takes a minute or more, so it runs as
  a background job (the `long` queue); background workers must be up.
- The draft is never saved by itself. It never fills salary, dates,
  vacancies or company facts; "About the Company" in the settings is
  added word for word. Work mode is set only when HR's points mention
  it, and years of experience in the points win over the model's guess.
- New skills are added to the Skill list only for users who may create
  Skills (HR Manager); others are told which ones to ask for.

### CV autofill and scanned CVs

After a CV upload on Profile > CV & ID, the portal shows "Check the details
from your CV". The button "Fill my profile from this CV" opens it again.

- Read from the CV: first and last name, mobile number, date of birth and
  nationality (only when the CV labels them), city, country, address,
  LinkedIn and portfolio links, headline, current employer, summary,
  skills, work history and education.
- Never read: e-mail (it is the login), gender, salary, notice period, ID
  and bank details.
- Empty profile fields are ticked; fields the candidate already filled
  keep their value unless the candidate ticks the CV's. Jobs and
  qualifications are added to the profile's rows, never replace them, and
  rows already there are not added twice.
- Contact details and skills come out well. Work history and education
  depend on the CV's layout, so rows are often only partly filled and the
  candidate completes them in the preview.
- Skills are the CV's own skills list plus every name in the site's Skill
  list that appears in the CV.
- Switch it off in Candidate Portal Settings, section CV Autofill.

Digital PDF and Word CVs need nothing extra. A scanned PDF (a picture of
the pages, no text in it) is read with Tesseract OCR, a free program on
the bench server:

```bash
sudo apt install tesseract-ocr     # English is included
tesseract --version                # check
bench setup requirements           # pypdfium2, which draws the pages for OCR
```

OCR runs once, when the CV is uploaded: at most the first 4 pages and 90
seconds, and the upload waits for it. The text is kept on the profile, so the ATS score
also uses it. Without Tesseract a scanned CV gives no text: the preview
says it could not be read and the ATS score finds nothing in the CV. The
pre-install check (`preflight.py`) notes when Tesseract is missing.

With Tesseract installed, the CV tab also offers **Scan with camera**: the
candidate photographs up to 4 pages of a printed CV (live camera, or photos
from the phone or computer), the browser joins them into one PDF
(`careers/src/lib/scanPdf.ts`) and uploads it as the CV, and OCR reads it.
Browsers open the live camera only over https or on localhost; on plain http
the window offers photos instead.

Tests for the reading rules (no site needed):

```bash
./env/bin/python -m unittest oerp_careers.tests.test_cv_parse
```

### Develop the portal

```bash
cd apps/oerp_careers/careers
yarn install
yarn dev        # Vite dev server
yarn build      # production build, same as bench build
yarn lint       # oxlint
```

### Sample data

Fictional training data (6 openings, 8 candidates at `@example.com` in
different stages, interviews, feedback, offers, one hired Employee):

```bash
bench --site <site> execute oerp_careers.sample_data.create
bench --site <site> execute oerp_careers.sample_data.remove
```

Sample candidates have no password. Set one with
`bench --site <site> set-password <email>` to sign in as them. Remove the
sample data before going live.

ATS test set (`ats_samples.py`, after the sample data): nine more fictional
candidates, from a strong match to an unrelated field, apply to Senior
Process Engineer, HSE Officer and Instrumentation Technician. `report`
scores them again, prints each breakdown and checks the expected order.
Their CVs are also in `docs/sample-cvs/`, to upload by hand on the portal.

```bash
bench --site <site> execute oerp_careers.ats_samples.create
bench --site <site> execute oerp_careers.ats_samples.report
bench --site <site> execute oerp_careers.ats_samples.remove
```

### User manual

`docs/user-manual/careers/` in the bench folder: an HTML manual with
screenshots (`img/`) and a printable PDF, for candidates, HR,
interviewers and administrators.

#### License

mit
