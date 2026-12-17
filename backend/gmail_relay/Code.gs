/**
 * Relais Gmail de MOOV (Google Apps Script, compte moov.app.maroc@gmail.com).
 *
 * Render (offre gratuite) bloque le SMTP : le serveur MOOV appelle ce script en HTTPS
 * et le script envoie l'email avec Gmail, comme l'ancienne version sur PythonAnywhere.
 *
 * Déploiement : Déployer > Nouveau déploiement > Application web,
 *   « Exécuter en tant que : Moi », « Qui a accès : Tout le monde ».
 * Le mot secret (MOOV_SECRET) doit être identique à GMAIL_RELAY_SECRET sur Render.
 */
var MOOV_SECRET = '__SECRET__';

function doPost(e) {
  try {
    var data = JSON.parse(e.postData.contents);
    if (!MOOV_SECRET || MOOV_SECRET === '__SECRET__' || data.secret !== MOOV_SECRET) {
      return reply_({ ok: false, error: 'forbidden' });
    }
    if (MailApp.getRemainingDailyQuota() < 1) {
      return reply_({ ok: false, error: 'quota' });
    }
    GmailApp.sendEmail(data.to, data.subject, data.text || '', {
      htmlBody: data.html || undefined,
      name: data.name || 'MOOV',
    });
    return reply_({ ok: true, remaining: MailApp.getRemainingDailyQuota() });
  } catch (err) {
    return reply_({ ok: false, error: String(err) });
  }
}

function reply_(obj) {
  return ContentService.createTextOutput(JSON.stringify(obj)).setMimeType(ContentService.MimeType.JSON);
}

/** À lancer une fois depuis l'éditeur pour autoriser l'envoi d'emails. */
function autoriser() {
  Logger.log('Mails restants aujourd\'hui : ' + MailApp.getRemainingDailyQuota());
}
