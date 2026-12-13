"""Public Privacy Policy and Terms pages, served at /privacy and /terms.

Keep these in step with what the code really does. Plain English plus a Nepali summary.
"""

UPDATED = "10 December 2026"
OWNER = "Birbahadur Ale"
CONTACT = "hello@feedcraft.uk"

_STYLE = """
<style>
  body{font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,"Noto Sans Devanagari",sans-serif;
       max-width:720px;margin:0 auto;padding:24px 18px 64px;line-height:1.6;color:#1f2937;background:#fff}
  h1{font-size:1.7rem;margin:.2em 0}
  h2{font-size:1.15rem;margin-top:1.8em;border-top:1px solid #e5e7eb;padding-top:1em}
  .muted{color:#6b7280;font-size:.92rem}
  .np{background:#f5f7ff;border-left:4px solid #6366f1;padding:12px 14px;border-radius:6px}
  table{border-collapse:collapse;width:100%;font-size:.95rem}
  td,th{border:1px solid #e5e7eb;padding:8px;text-align:left;vertical-align:top}
  th{background:#f9fafb}
  a{color:#4f46e5}
  nav{margin-bottom:1em}
</style>
"""


def _page(title: str, body: str) -> str:
    return (f"<!DOCTYPE html><html lang='en'><head><meta charset='utf-8'>"
            f"<meta name='viewport' content='width=device-width,initial-scale=1'><title>{title}</title>"
            f"{_STYLE}</head><body><nav class='muted'><a href='/privacy'>Privacy</a> · "
            f"<a href='/terms'>Terms</a></nav>{body}</body></html>")


PRIVACY_HTML = _page("AI Saathi – Privacy Policy", f"""
<h1>Privacy Policy</h1>
<p class="muted">AI Saathi and Saathi Kids · Last updated {UPDATED}</p>

<div class="np">
<strong>नेपालीमा छोटकरीमा:</strong><br>
हामी धेरै थोरै जानकारी राख्छौं। AI साथीमा तपाईंका पछिल्ला सन्देशहरू बढीमा २४ घण्टासम्म मात्र राखिन्छन्।
Saathi Kids मा बच्चाको पहिलो नाम वा उपनाम मात्र राखिन्छ, कुराकानी राखिँदैन।
भुक्तानी Stripe ले सुरक्षित रूपमा लिन्छ; हामीले तपाईंको कार्ड नम्बर कहिल्यै देख्दैनौं।
जवाफ बनाउन सन्देशहरू AI सेवा (Anthropic) मा पठाइन्छन्।
/delete पठाएर जुनसुकै बेला आफ्नो जानकारी मेटाउन सक्नुहुन्छ।
प्रश्न भए इमेल गर्नुहोस्: <a href="mailto:{CONTACT}">{CONTACT}</a>
</div>

<h2>1. Who we are</h2>
<p>AI Saathi (Telegram <strong>@Nepali_Saathi_bot</strong>) and Saathi Kids (Telegram <strong>@Saathi_Kids_bot</strong>)
are run by {OWNER}, a sole trader based in the United Kingdom (trading as AI Saathi / FeedCraft).
We are the "controller" of your personal data under UK data protection law (UK GDPR).
Contact: <a href="mailto:{CONTACT}">{CONTACT}</a>.</p>

<h2>2. What we collect and why</h2>
<table>
<tr><th>Data</th><th>Why we use it</th><th>How long we keep it</th></tr>
<tr><td>Your Telegram chat ID</td><td>To reply to you and know which plan you have</td>
    <td>While you use the service. Removed by /delete unless a paid plan is still running.</td></tr>
<tr><td>Your messages to AI Saathi</td><td>To create a reply. The last few messages are kept so the chat makes sense.</td>
    <td>Up to 24 hours, then deleted automatically. /delete removes them straight away.</td></tr>
<tr><td>Saathi Kids: your child's first name or nickname</td><td>To make stories personal</td>
    <td>Until you send /delete in Saathi Kids</td></tr>
<tr><td>Saathi Kids: messages and stories</td><td>To create the story or answer</td>
    <td>Not saved by us after the reply is sent</td></tr>
<tr><td>Usage counts (number of messages per day, free messages left)</td><td>Free trial and fair-use limits</td>
    <td>While you use the service; /delete removes them</td></tr>
<tr><td>Payment details: email address, Stripe customer and subscription IDs, plan status and end date</td>
    <td>To give you access you paid for, and to keep business records</td>
    <td>While your plan is active, and afterwards as long as UK tax and accounting rules require</td></tr>
</table>
<p>We do <strong>not</strong> see or store your card or bank details. Stripe handles all payments.
Please never send passport, visa, bank or National Insurance numbers in the chat. We do not need them.</p>

<h2>3. Our legal reasons (lawful basis)</h2>
<ul>
<li><strong>Contract:</strong> to provide the chat, stories and paid plans you asked for.</li>
<li><strong>Legitimate interests:</strong> to keep the service safe, stop misuse and fix errors.</li>
<li><strong>Legal obligation:</strong> to keep payment records for tax.</li>
</ul>

<h2>4. Children</h2>
<p>Saathi Kids is made for <strong>parents to use together with their children</strong> (age 5–10).
The parent sets it up and stays in charge. We only ask for the child's first name or nickname, and we tell the AI never to ask
children for personal details such as surname, address, school or photos. We do not use children's data for advertising or profiling.
Telegram has its own age rules for account holders.</p>

<h2>5. Who we share data with</h2>
<p>We only share what is needed to run the service:</p>
<ul>
<li><strong>Telegram</strong>: delivers the messages (Telegram's own privacy policy applies to your Telegram account).</li>
<li><strong>Anthropic</strong> (Claude AI): receives your message so the AI can write a reply.</li>
<li><strong>Cloudflare</strong>: hosts the bot and its database.</li>
<li><strong>Stripe</strong>: takes payments and manages subscriptions.</li>
</ul>
<p>Some of these companies process data outside the UK (for example in the USA). They use legal safeguards approved for
UK data, such as standard contractual clauses. We never sell your data.</p>

<h2>6. Your rights</h2>
<p>You can ask to see, correct or delete your data, or object to how we use it.
The quickest way to delete chat data is to send <strong>/delete</strong> in the bot. For anything else, email
<a href="mailto:{CONTACT}">{CONTACT}</a>. We will reply within one month.</p>
<p>If you are unhappy, you can complain to the Information Commissioner's Office (ICO):
<a href="https://ico.org.uk/make-a-complaint/">ico.org.uk</a> · 0303 123 1113.</p>

<h2>7. Changes</h2>
<p>If we change this policy we will update the date at the top. Big changes will also be announced in the bot.</p>
""")


TERMS_HTML = _page("AI Saathi – Terms of Service", f"""
<h1>Terms of Service</h1>
<p class="muted">AI Saathi and Saathi Kids · Last updated {UPDATED}</p>

<div class="np">
<strong>नेपालीमा छोटकरीमा:</strong><br>
AI साथी एउटा AI सहयोगी हो; यसले कहिलेकाहीँ गल्ती गर्न सक्छ। यो कानुनी, अध्यागमन (भिसा), स्वास्थ्य वा आर्थिक सल्लाह होइन।
सदस्यता हरेक हप्ता, महिना वा वर्ष आफैं नवीकरण हुन्छ। /manage बाट जुनसुकै बेला रद्द गर्न सकिन्छ।
पहिलो भुक्तानीको १४ दिनभित्र सन्तुष्ट नभए पूरै पैसा फिर्ता माग्न सक्नुहुन्छ।
प्रश्न भए इमेल गर्नुहोस्: <a href="mailto:{CONTACT}">{CONTACT}</a>
</div>

<h2>1. About the service</h2>
<p>AI Saathi (@Nepali_Saathi_bot) and Saathi Kids (@Saathi_Kids_bot) are Telegram bots run by {OWNER},
a sole trader in the United Kingdom. They use artificial intelligence (AI) to help with English practice, CVs, emails,
letters, interview practice, Nepal travel questions, and bilingual bedtime stories for children.</p>

<h2>2. Please read: AI can make mistakes</h2>
<ul>
<li>Answers are written by AI and may sometimes be wrong. Please check anything important.</li>
<li>AI Saathi does <strong>not</strong> give legal, immigration or visa, medical, tax or financial advice.
For those, please speak to a qualified or regulated professional (for example GOV.UK, Citizens Advice, NHS 111, your GP).</li>
<li>We never promise jobs, visas or income.</li>
</ul>

<h2>3. Saathi Kids</h2>
<p>Saathi Kids is for <strong>parents to use together with their children</strong> (age 5–10). The parent is responsible for
supervising its use. We design the stories and answers to be gentle and child-safe, but a parent should always be present.</p>

<h2>4. Free trial and plans</h2>
<table>
<tr><th>Plan</th><th>Price</th><th>How it works</th></tr>
<tr><td>Weekly</td><td>£2.00 per week</td><td>Renews every week until you cancel</td></tr>
<tr><td>Monthly</td><td>£6.99 per month</td><td>Renews every month until you cancel</td></tr>
<tr><td>Yearly</td><td>£69.00 per year</td><td>Renews every year until you cancel</td></tr>
<tr><td>Travel Saathi pass</td><td>£9.99 one payment</td><td>30 days of access. Does not renew.</td></tr>
<tr><td>Nepal Monthly (paid in Nepal)</td><td>NPR 399</td><td>30 days, paid by eSewa, Khalti or bank QR. Does not renew.</td></tr>
<tr><td>Nepal Yearly (paid in Nepal)</td><td>NPR 4,000 (opening offer)</td><td>1 year, paid by eSewa, Khalti or bank QR. Does not renew.</td></tr>
</table>
<p>Free users get 5 AI messages a day. Paid plans include up to 100 messages a day (Travel Saathi pass: 50 a day), as a fair-use limit. One paid plan unlocks both AI Saathi and Saathi Kids.
Prices are in British pounds (GBP). Payments are taken securely by Stripe.</p>
<p><strong>Fair use:</strong> paid plans include up to 30 AI messages a day in AI Saathi and up to 10 stories or answers a day in
Saathi Kids. Limits reset every day. This keeps the service affordable for everyone.</p>

<h2>5. Cancelling</h2>
<p>You can cancel any time by sending <strong>/manage</strong> in AI Saathi, or by emailing us.
After you cancel, you keep access until the end of the period you have already paid for, and you will not be charged again.</p>

<h2>6. Refunds</h2>
<ul>
<li>If you are not happy, ask within <strong>14 days of your first payment</strong> and we will give you a <strong>full refund</strong>.</li>
<li>After 14 days we do not refund part-used weeks, months or years, but you can cancel at any time so you are not charged again.</li>
<li>If something goes wrong on our side (for example you were charged twice, or the service did not work), we will put it right.</li>
<li>To ask for a refund, email <a href="mailto:{CONTACT}">{CONTACT}</a> with the email address you used to pay.</li>
</ul>
<p>Nothing in these terms affects your legal rights as a consumer.</p>

<h2>7. Using the service fairly</h2>
<p>Please do not use the bots for anything illegal, harmful, abusive, or to try to break or overload them.
We may limit or stop access if this happens. Please do not share passwords, ID or bank numbers in the chat.</p>

<h2>8. Our responsibility</h2>
<p>We work hard to keep the service running, but it may sometimes be unavailable (for example if Telegram, our AI provider
or our hosting has a problem). As far as the law allows, our total responsibility to you is limited to the amount you paid us
in the last 12 months. We do not limit responsibility where the law does not allow it.</p>

<h2>9. Changes and contact</h2>
<p>We may update these terms or prices. If a change affects your paid plan, we will tell you in the bot before it applies,
and you can cancel. These terms are governed by the law of England and Wales.</p>
<p>Questions: <a href="mailto:{CONTACT}">{CONTACT}</a>. See also our <a href="/privacy">Privacy Policy</a>.</p>
""")
