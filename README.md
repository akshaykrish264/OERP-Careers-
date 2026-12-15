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
- **ATS score** (`ats.py`): rule-based keyword match of required skills,
  years of experience and profile quality, 0 to 100. No AI and no data
  leaves the server.
- **Report**: Candidate Ranking.
- **Notifications**: seven `Careers: ...` email notifications, created on
  install and migrate.
- **Job Offer**: class override (`overrides.CareersJobOffer`), offer
  letter print format "Candidate Offer Letter", Employee created
  automatically when the candidate submits joining details (a setting).
- **Access**: registration gives the Candidate role; candidates are kept
  out of the desk (`access.enforce_candidate_access`). `/jobs` redirects
  to `/careers/openings`.

### Install

```bash
bench get-app <path-or-repo-of-oerp_careers>
bench --site <site> install-app oerp_careers
bench build --app oerp_careers
```

`bench build` runs this app's `build` script, which builds the React app
into `oerp_careers/public/careers` and copies the entry page to
`www/careers.html`. After install, open Candidate Portal Settings and set
up an outgoing Email Account, or no careers emails are sent.

Restart the bench after install so the worker and scheduler pick up the
new hooks.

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

### User manual

`docs/user-manual/careers/` in the bench folder: an HTML manual with
screenshots (`img/`) and a printable PDF, for candidates, HR,
interviewers and administrators.

#### License

mit
