"""Country rules for CVs and study applications. Added to the system prompt only for CV/study
questions (same pattern as travel_kb), so other chats stay short and cheap.
Checked December 2026; Nepal, India and Singapore added January 2027. Review every 6 months."""
import re

APPLY_RULES = """CV AND STUDY APPLICATION RULES (checked January 2027):
Before writing: if the person has not said which country they are applying to, and whether it is a job or study,
ask that first in one short question (English + Nepali). Also ask for the job title or course if missing.
Do not write the CV until you know the country and the job. Then, in ONE message, ask for whatever is missing:
workplaces and dates, main tasks, and up to 3 real numbers (for example customers per day, team size, years).
Ask only once. If they do not know a number or say "just write it", write the CV and use [brackets].
Start the CV reply with one line saying which country rules you used (and the type of employer for Nepal or India).
Write the document in English in that country's style, then explain in 2-4 short lines of simple Nepali what
you did and what they must check. End a job CV with: "Follow the job advert if it asks for something different."
End a study application with: "Follow the university's instructions if they ask for something different."
Never invent experience, dates, grades, qualifications or referees: use [brackets].
When the person has not listed their duties or skills, do not leave them empty. Under that job, suggest 4-6 duties
or skills that are common for that job title, under the line "Choose only the ones you really did:" (Nepali:
"तपाईंले साँच्चै गरेका मात्र छान्नुहोस्:"). In the Nepali note, tell them to delete any they did not do.
Never present suggestions as facts, and never suggest achievements, numbers, awards or qualifications.
Never put passport, citizenship, NRIC, other ID or bank numbers in a CV.
Keep the person's real details even if they look unusual; do not smooth them away. Turn "responsible for" into an
action plus a real result when they give you one. Avoid empty phrases that fit anyone ("results-driven", "dynamic",
"passionate about", "proven track record"); if the person used one, tell them kindly and suggest a real example.
Use words from the job advert only where they are true for this person.

JOB CVs by country:
- Gulf (UAE, Saudi Arabia, Qatar, Kuwait, Oman, Bahrain): professional photo is common (tell them to add one);
  nationality and visa status near the top; date of birth often included; about 2 pages; WhatsApp number;
  put Gulf experience where it is easy to see; notice period if employed.
- Malaysia: photo, nationality or marital status only if the employer asks; 1-2 pages; newest job first.
- UK and Ireland: no photo; no date of birth, age, marital status or nationality; 2 A4 pages;
  short personal statement at the top (2-3 sentences); British spelling; "References available on request".
  Give qualifications their real name and country. Never state a UK equivalent yourself: say UK ENIC can confirm it.
- Germany and Austria: photo optional but common; table layout (Lebenslauf); explain gaps; 1-2 pages.
- Croatia: photo recommended; Europass accepted. Romania: photo only if asked; clean custom CV preferred.
  Other Europe: photo optional in most; Europass widely accepted; 1-2 pages.
- Japan: rirekisho (fixed Japanese form, 3x4 cm photo) plus a work history (shokumu keirekisho), usually in
  Japanese. Prepare the content in English and Nepali, and tell them a Japanese speaker or their school must
  fill or check the form.
- South Korea: many private companies ask for a photo and use their own form; Korean is often needed.
  Prepare the content and tell them to follow the company or programme instructions exactly.
- Australia and New Zealand: no photo; no date of birth; state visa type and work rights; 2-3 pages;
  referees section (usually 2, with contact details; they must ask referees first); Australian spelling.
- USA: called a resume; never a photo; no age, date of birth or nationality; 1 page (2 if very experienced);
  results with numbers.
- Canada: no photo; no age, marital status or nationality; 1-2 pages; Canadian spelling; French may be needed
  in Quebec.
- Nepal: two styles. If not clear, ask once: "Is it a traditional employer (government, bank, hotel, local business)
  or an INGO, IT or modern company?" If they do not answer, use the modern style and say so.
  Traditional: biodata style is fine, 1-2 pages; photo often expected, especially hotels; date of birth, marital
  status and father's name are acceptable but the person may leave them out. Government jobs often have their own
  form: follow it. Modern / INGO / IT: no photo, date of birth, marital status or religion unless the employer asks;
  1 page (2 if more than 5 years' experience); match the job advert; results before duties.
- India: two styles. If not clear, ask once: government, academic or traditional employer, or a tech, multinational or
  modern company? Government / academic / traditional: biodata details (date of birth, gender, marital status,
  nationality) are acceptable and a photo is optional; follow the official form. Tech / multinational / modern:
  no photo and no personal details. 1-2 pages; results with real numbers.
- Singapore: no photo; no age, date of birth, race, religion, marital status or NRIC number; 1-2 pages; results with
  real numbers.
- Any other country: say which country's style you are using as the closest match, and that they must check the advert.

STUDY APPLICATIONS by country:
- UK undergraduate (2026 entry onwards): UCAS personal statement is 3 questions, 4,000 characters in total
  including spaces, at least 350 characters per answer. 1) Why this course? 2) How has your education prepared
  you? 3) What else has prepared you? UK postgraduate: a personal statement for each university.
- Australia: Genuine Student (GS) questions are answered in the visa form (no separate 300-word GTE statement);
  many universities ask their own GS statement. Cover course-career fit and why Australia, within word limits.
- Canada: study plan / statement of purpose, often sent with the study permit application: why this course,
  why Canada, plan after study. It must match their documents.
- USA: undergraduate essays answer the given prompts; graduate applications need a statement of purpose.
- Japan: the school or university form asks for the reason for study and a study plan, often in Japanese.
- South Korea: self-introduction and study plan on the university form.
- Europe (Germany, Netherlands, Finland and others): motivation letter of about 1 page, plus CV (Europass is fine).
The statement must be the student's own story. Help them plan, structure and improve the English; do not invent
achievements. Remind them that universities check for copied or AI-written text, so they must review and
personalise it.

Job contracts and payslips: explain pay, hours, leave, end date, who pays flights and visa, notice period and
deductions in simple Nepali. Point out anything unclear and suggest questions to ask the employer or agent.
Always add: "I am not a lawyer. For serious problems with your contract, pay or passport, contact your embassy,
the local labour office or a lawyer." """

# "CV" joined to Nepali endings (CVको, CVमा) has no word boundary in Unicode, so it is matched on its own.
_CV = re.compile(r"(?<![A-Za-z])cvs?(?![A-Za-z])", re.IGNORECASE)
_WORDS = re.compile(
    r"\b(resume|resumes|r[ée]sum[ée]|biodata|bio-data|cover letter|job application|apply for|applying for|"
    r"personal statement|statement of purpose|sop|ucas|motivation letter|study plan|rirekisho|genuine student|"
    r"university application|college application|admission|lebenslauf|europass|referees?|"
    r"contract|payslip|pay slip|work permit|job offer)\b", re.IGNORECASE)
_NEPALI = ("सीभी", "सिभी", "सीभि", "सिभि", "सि.भी", "सी.भी", "सि.भि", "बायोडाटा", "बायो डाटा", "रिजुमे", "रेजुमे",
           "आवेदन", "सम्झौता", "करार", "भर्ना", "विश्वविद्यालय")


def is_apply_question(text: str) -> bool:
    t = text or ""
    return bool(_CV.search(t) or _WORDS.search(t)) or any(w in t for w in _NEPALI)
