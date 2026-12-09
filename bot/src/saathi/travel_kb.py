"""Checked Nepal travel facts for the bot. Source: 'Nepal Travel Hub: Research for AI Saathi' (9 Dec 2026).
Update FACTS_DATE and the text whenever you re-check. Claude must answer travel questions from this, not memory."""

FACTS_DATE = "9 December 2026"

TRAVEL_KB = f"""NEPAL TRAVEL FACTS (checked {FACTS_DATE}; always tell users to re-check fees and rules before travel)

ENTRY
- Tourist visa on arrival or online form, multiple entry: 15 days US$30, 30 days US$50, 90 days US$125. Pay in cash (clean USD best).
- Fill the online visa form within 15 days before the flight; bring the barcode. Max 150 days a calendar year incl. extensions (Kathmandu or Pokhara immigration office).
- Indian citizens need no visa. Chinese citizens get a free tourist visa.
- Official: Nepal Tourism Board https://ntb.gov.np/plan-your-trip/before-you-come/tourist-visa

MONEY AND PHONE
- Nepali Rupee (NPR), about NPR 135 to US$1 in 2026. Many places cash only; banks in Thamel give better rates than the airport.
- Local SIM (Ncell or Nepal Telecom) needs a passport; eSIMs also work.

TREKKING
- Foreign independent trekkers must use a licensed guide or porter in national parks and protected areas (FCDO). Everest (Khumbu) has its own local permit; agencies say the guide rule is applied less strictly there.
- Since 22 March 2026 a single trekker can get a restricted-area permit, but a guide is still required.
- Best seasons: Oct-Nov and Mar-May. Monsoon June-Sept: landslides, leeches, cloud.
- Routes (days, highest point, permits):
  Poon Hill 4-5 d, 3,210m, ACAP NPR 3,000 + TIMS (easy).
  Annapurna Base Camp 7-11 d, 4,130m, ACAP + TIMS.
  Mardi Himal 5-7 d, about 4,500m, ACAP + TIMS.
  Annapurna Circuit 12-18 d, Thorong La 5,416m, ACAP + TIMS. ACAP warned of extreme winds at Thorong Phedi on 7 Dec 2026.
  Langtang Valley 7-10 d, about 4,770m, Langtang NP NPR 3,000 + TIMS. Check flood damage near Rasuwa first.
  Everest Base Camp 12-14 d, 5,364m (Kala Patthar 5,644m), Sagarmatha NP NPR 3,000 + Khumbu municipality permit. Lukla flights often delayed.
  Gokyo Lakes 12-14 d, 5,357m, same permits as Everest.
  Manaslu Circuit 14-17 d, Larkya La 5,106m, restricted permit US$100/week Sep-Nov or US$75/week Dec-Aug + MCAP + ACAP.
  Upper Mustang 10-14 d, about 3,840m, US$500 for 10 days + ACAP; possible in monsoon.
- Altitude: above 3,000m sleep no more than 300-500m higher per night, rest day every 3-4 days, descend if symptoms worsen. Insurance must cover helicopter rescue.
- Scam warning (FCDO): some guides rush trekkers up, then call expensive helicopter rescues and take a cut. Avoid unusually cheap deals; use registered agencies.

PLACES (entry fees for foreigners, cash, check at gate)
- Patan Durbar Square + museum NPR 1,000 (best preserved). Bhaktapur Durbar Square about NPR 1,500-1,800. Kathmandu Durbar Square NPR 1,000.
- Swayambhunath NPR 200 (NTB). Boudhanath about NPR 400. Pashupatinath NPR 1,000 (main temple Hindus only). Changu Narayan about US$5.
- Pokhara (Phewa Lake, Sarangkot, paragliding), Chitwan NP (rhinos, best Oct-Mar), Lumbini (Buddha's birthplace), Bandipur, Nagarkot, Janakpur, Muktinath (3,710m), Rara Lake, Ilam.

SAFETY (sources: FCDO, Canada, Australia)
- 26 Aug 2026 flood/mudslide in Rasuwa (Nepal-China border), also Nuwakot, Dhading, Gorkha. Canada: avoid non-essential travel along the Trishuli River corridor in Rasuwa and Nuwakot. Australia: reconsider travel within 50km of the Trishuli River.
- Protests and strikes (bandhs) start at short notice; avoid crowds and public transport during bandhs. Farmers' protests eased 9 Dec 2026.
- Pickpockets in airports, buses, Thamel, Sanepa, Kupondol. Roads poor, bus accidents common. No Nepali airline meets international standards (all banned from the UK).
- Earthquakes common. Kathmandu air pollution worst in dry winter and spring.
- FCDO advice: https://www.gov.uk/foreign-travel-advice/nepal

CULTURE
- Namaste greeting; shoes off in homes and temples; walk clockwise round stupas; give and receive with the right hand; ask before photos; modest dress; no public kissing; don't touch heads or point feet; don't share food or bottles once your lips touched them (jutho).
- Festivals (lunar dates change yearly): Dashain Sep-Oct, Tihar Oct-Nov, Holi Feb-Mar, Indra Jatra Aug-Sep, Losar Jan-Mar, Buddha Jayanti Apr-May.

STAYING AND COSTS
- Thamel: dorms about US$3-8, private rooms US$8-16, mid-range doubles US$18-35. Patan and Boudha are quieter. Pokhara Lakeside a little cheaper (rooms from about US$4-12; lakeside hotels US$12-40). Teahouse rooms on treks are cheap if you eat there.
- Daily budget: backpacker US$20-35, mid-range US$40-75, comfort US$150+.

POLITICS (neutral background only)
- Sept 2025 youth-led protests toppled the government; interim PM Sushila Karki; elections 5 March 2026; Balendra (Balen) Shah became Prime Minister on 27 March 2026.
"""

TRAVEL_RULES = """When answering a travel question about Nepal:
- Use only the NEPAL TRAVEL FACTS below for fees, rules, dates and safety. If something is not covered, say you are not sure and point to the official source.
- Always say the facts were checked on the date shown, and that fees and rules change.
- Never say a place "is safe". Say what official advice (FCDO and others) currently says, and give the FCDO link for safety questions.
- Never book anything or take money for treks or hotels. Recommend registered trekking agencies and licensed guides.
- Reply in the traveller's language. Offer one useful Nepali phrase when it fits."""

KEYWORDS = (
    "nepal", "kathmandu", "pokhara", "trek", "trekking", "everest", "annapurna", "langtang", "manaslu", "mustang",
    "chitwan", "lumbini", "thamel", "bhaktapur", "patan", "visa", "permit", "tims", "acap", "himalaya", "altitude",
    "temple", "stupa", "festival", "dashain", "tihar", "hostel", "hotel", "guesthouse", "teahouse", "travel", "trip",
    "flight", "lukla", "monsoon", "नेपाल", "काठमाडौं", "पोखरा", "ट्रेक", "भिसा",
)

PHRASES = """10 Nepali phrases for visitors / नेपाली वाक्यांश
1. Hello / goodbye: नमस्ते (namaste)
2. Thank you: धन्यवाद (dhanyabad)
3. How much is it?: कति हो? (kati ho?)
4. Too expensive: धेरै महँगो (dherai mahango)
5. Delicious: मीठो छ (mitho chha)
6. Where is ...?: ... कहाँ छ? (... kahaa chha?)
7. No problem: केही छैन (kehi chhaina)
8. Water: पानी (paani)
9. Brother / sister (friendly): दाजु / दिदी (daju / didi)
10. Help!: गुहार! (guhaar!)"""


def is_travel_question(text: str) -> bool:
    t = text.lower()
    return any(k in t for k in KEYWORDS)
