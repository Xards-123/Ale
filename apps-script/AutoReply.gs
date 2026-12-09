/**
 * AI Saathi Gmail channel. Runs free inside your Google account (Apps Script).
 * It does NOT call Claude itself: it sends each email to your bot (/email/reply), which applies the
 * same paywall as Telegram and WhatsApp. Paying members get answers; others get the free taster,
 * then the join link.
 *
 * Setup (once):
 *  1. script.google.com > New project > paste this file.
 *  2. Project Settings > Script Properties:
 *       BOT_URL         https://ai-saathi-bot.<your-subdomain>.workers.dev
 *       INTERNAL_TOKEN  the same long random string you set as the Worker secret
 *       AUTO_SEND       false   (false = replies saved as Drafts for you to check; true = sent)
 *  3. Run installTrigger() once and approve the Gmail permissions.
 */

const LABEL_DONE = 'saathi/done';

function installTrigger() {
  ScriptApp.getProjectTriggers().forEach(t => ScriptApp.deleteTrigger(t));
  ScriptApp.newTrigger('processInbox').timeBased().everyMinutes(10).create();
}

function processInbox() {
  const props = PropertiesService.getScriptProperties();
  const me = Session.getEffectiveUser().getEmail().toLowerCase();
  const done = GmailApp.getUserLabelByName(LABEL_DONE) || GmailApp.createLabel(LABEL_DONE);
  const autoSend = props.getProperty('AUTO_SEND') === 'true';

  const threads = GmailApp.search(
    'in:inbox is:unread newer_than:2d -label:' + LABEL_DONE +
    ' -category:promotions -category:social -category:updates -category:forums', 0, 15);

  threads.forEach(thread => {
    const msg = thread.getMessages().pop();
    const fromHeader = msg.getFrom();
    const from = (fromHeader.match(/<([^>]+)>/) || [null, fromHeader])[1].trim().toLowerCase();
    if (from === me || /no-?reply|mailer-daemon|notifications?@/.test(from) || msg.getHeader('List-Unsubscribe')) {
      thread.addLabel(done);
      return;
    }
    const res = UrlFetchApp.fetch(props.getProperty('BOT_URL') + '/email/reply', {
      method: 'post',
      contentType: 'application/json',
      headers: { 'x-internal-token': props.getProperty('INTERNAL_TOKEN') },
      payload: JSON.stringify({ from: from, subject: msg.getSubject(), text: msg.getPlainBody().slice(0, 3000) }),
      muteHttpExceptions: true,
    });
    if (res.getResponseCode() !== 200) {
      console.error('Bot error ' + res.getResponseCode() + ': ' + res.getContentText());
      return; // left unlabelled, retried next run
    }
    const reply = JSON.parse(res.getContentText()).reply;
    if (autoSend) thread.reply(reply); else thread.createDraftReply(reply);
    thread.addLabel(done);
  });
}
