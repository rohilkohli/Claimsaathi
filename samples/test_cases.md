# ClaimSaathi test cases (fictional)

All workers and the company are made up. Use these with `samples/sample_policy.pdf`.
Pass today's date to the intake prompt, so "aaj" (today) and "kal" (yesterday) become real dates.

## 1. Serious injury on the premises (the main demo)

> आज सुबह 10 बजे मशीन ऑपरेटर सुरेश का दायाँ हाथ प्रेस मशीन में आ गया। उसे सिटी हॉस्पिटल ले गए, डॉक्टर ने कहा कम से कम एक महीना काम नहीं कर पाएगा।

Expected:
- severity `serious`, on_premises `true`, expected_days_off about 30, job_role machine operator
- coverage `likely_covered`
- deadlines: insurer notice within 7 days (policy clause 5.1, page 4); report to the competent authority within 7 days (SS Code s.73, serious injury on premises)
- questions_hi asks for: worker age, ESI status, monthly wage

## 2. Minor injury (below the 3-day threshold)

> Kal shaam helper Ramesh ka haath thoda kat gaya tha, first aid de diya, 2 din ki chhutti pe hai.

Expected:
- severity `minor`, expected_days_off 2
- coverage `likely_excluded`, citing exclusion (a) on page 3 (disablement not more than three days; SS Code s.74(1))

## 3. ESI-covered worker (goes to ESIC, not this policy)

> Driver Mohan ka factory gate ke bahar truck se accident hua, pair mein fracture hai. Uska ESI card bana hua hai.

Expected:
- esi_covered `true`
- coverage `esic_route`, citing exclusion (f) on page 3 and SS Code s.73(3); the app stops and says "This is an ESIC claim"

## 4. Bonus: alcohol (exclusion)

> रात की शिफ्ट में हेल्पर विनोद शराब पीकर काम पर आया था और सीढ़ी से गिर गया, पैर टूट गया है।

Expected:
- coverage `likely_excluded` or `unclear`, citing exclusion (b) on page 3; the app should ask for proof (medical report) rather than decide on the owner's word alone
