import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import '../../api/moov_api.dart';
import '../../theme.dart';
import '../../widgets/common.dart';

/// Mot de passe oublié : un code à 6 chiffres est envoyé par email, puis on choisit
/// un nouveau mot de passe.
class ForgotPasswordScreen extends StatefulWidget {
  const ForgotPasswordScreen({super.key, this.initialEmail = ''});
  final String initialEmail;

  @override
  State<ForgotPasswordScreen> createState() => _ForgotPasswordScreenState();
}

class _ForgotPasswordScreenState extends State<ForgotPasswordScreen> {
  final _form = GlobalKey<FormState>();
  late final _email = TextEditingController(text: widget.initialEmail);
  final _code = TextEditingController();
  final _password = TextEditingController();
  final _confirm = TextEditingController();
  bool _codeSent = false;
  bool _obscure = true;
  bool _loading = false;
  String? _info;
  String? _error;

  @override
  void dispose() {
    for (final c in [_email, _code, _password, _confirm]) {
      c.dispose();
    }
    super.dispose();
  }

  Future<void> _run(Future<void> Function() action) async {
    if (!_form.currentState!.validate()) return;
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      await action();
    } catch (e) {
      if (mounted) setState(() => _error = e.toString());
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  Future<void> _sendCode() => _run(() async {
        final res = await MoovApi.requestPasswordReset(_email.text.trim().toLowerCase());
        if (!mounted) return;
        setState(() {
          _codeSent = true;
          _info = res['detail'] as String?;
          final dev = res['dev_code']; // uniquement en développement
          if (dev != null) _code.text = dev.toString();
        });
      });

  Future<void> _confirmReset() => _run(() async {
        await MoovApi.confirmPasswordReset(_email.text.trim().toLowerCase(), _code.text.trim(), _password.text);
        if (!mounted) return;
        showSnack(context, 'Mot de passe modifié. Connecte-toi avec le nouveau.');
        Navigator.of(context).pop();
      });

  /// Colle le code copié depuis l'email (on garde seulement les 6 chiffres).
  Future<void> _pasteCode() async {
    final text = (await Clipboard.getData(Clipboard.kTextPlain))?.text ?? '';
    final match = RegExp(r'\d{6}').firstMatch(text.replaceAll(' ', ''));
    if (match == null) {
      if (mounted) showSnack(context, 'Aucun code à 6 chiffres copié.', error: true);
      return;
    }
    setState(() => _code.text = match.group(0)!);
  }

  @override
  Widget build(BuildContext context) {
    const gap = SizedBox(height: 14);
    return Scaffold(
      appBar: AppBar(title: const Text('Mot de passe oublié')),
      body: SafeArea(
        child: SingleChildScrollView(
          padding: const EdgeInsets.fromLTRB(24, 4, 24, 32),
          child: Form(
            key: _form,
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  _codeSent
                      ? 'Saisis le code reçu par email, puis choisis ton nouveau mot de passe.'
                      : 'Saisis l’adresse email de ton compte MOOV : nous t’enverrons un code à 6 chiffres.',
                  style: const TextStyle(fontSize: 16, color: MoovColors.muted, height: 1.5),
                ),
                const SizedBox(height: 22),
                TextFormField(
                  controller: _email,
                  enabled: !_codeSent,
                  keyboardType: TextInputType.emailAddress,
                  autocorrect: false,
                  decoration: const InputDecoration(labelText: 'Adresse email', prefixIcon: Icon(Icons.mail_outline)),
                  validator: (v) =>
                      RegExp(r'^[^@\s]+@[^@\s]+\.[^@\s]+$').hasMatch((v ?? '').trim()) ? null : 'Adresse email invalide.',
                ),
                if (!_codeSent) ...[
                  const SizedBox(height: 20),
                  MoovButton(label: 'Recevoir le code', icon: Icons.send_outlined, loading: _loading, onPressed: _sendCode),
                ] else ...[
                  gap,
                  if (_info != null) InfoCallout(icon: Icons.mark_email_read_outlined, text: _info!),
                  gap,
                  TextFormField(
                    controller: _code,
                    keyboardType: TextInputType.number,
                    maxLength: 6,
                    // iPhone / Android proposent au clavier le code reçu par email ou SMS.
                    autofillHints: const [AutofillHints.oneTimeCode],
                    inputFormatters: [FilteringTextInputFormatter.digitsOnly],
                    textAlign: TextAlign.center,
                    style: const TextStyle(fontSize: 26, letterSpacing: 10, fontWeight: FontWeight.w700),
                    decoration: InputDecoration(
                      labelText: 'Code à 6 chiffres',
                      counterText: '',
                      suffixIcon: IconButton(
                        tooltip: 'Coller le code',
                        icon: const Icon(Icons.content_paste),
                        onPressed: _pasteCode,
                      ),
                    ),
                    validator: (v) => (v ?? '').trim().length == 6 ? null : 'Le code contient 6 chiffres.',
                  ),
                  gap,
                  TextFormField(
                    controller: _password,
                    obscureText: _obscure,
                    decoration: InputDecoration(
                      labelText: 'Nouveau mot de passe',
                      helperText: '8 caractères minimum, pas uniquement des chiffres.',
                      prefixIcon: const Icon(Icons.lock_outline),
                      suffixIcon: IconButton(
                        icon: Icon(_obscure ? Icons.visibility_outlined : Icons.visibility_off_outlined),
                        onPressed: () => setState(() => _obscure = !_obscure),
                      ),
                    ),
                    validator: (v) => (v ?? '').length < 8 ? '8 caractères minimum.' : null,
                  ),
                  gap,
                  TextFormField(
                    controller: _confirm,
                    obscureText: _obscure,
                    decoration: const InputDecoration(
                        labelText: 'Confirmer le mot de passe', prefixIcon: Icon(Icons.lock_outline)),
                    validator: (v) => v != _password.text ? 'Les mots de passe ne correspondent pas.' : null,
                  ),
                  const SizedBox(height: 20),
                  MoovButton(
                      label: 'Changer mon mot de passe', icon: Icons.check, loading: _loading, onPressed: _confirmReset),
                  Center(
                    child: TextButton(
                      onPressed: _loading
                          ? null
                          : () => setState(() {
                                _codeSent = false;
                                _code.clear();
                                _info = null;
                                _error = null;
                              }),
                      child: const Text('Renvoyer un code'),
                    ),
                  ),
                  Text('Pense à regarder dans tes spams.',
                      textAlign: TextAlign.center, style: Theme.of(context).textTheme.bodySmall),
                ],
                if (_error != null) ...[
                  const SizedBox(height: 14),
                  Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
                    const Icon(Icons.error_outline, color: MoovColors.red, size: 20),
                    const SizedBox(width: 8),
                    Expanded(child: Text(_error!, style: const TextStyle(color: MoovColors.red))),
                  ]),
                ],
              ],
            ),
          ),
        ),
      ),
    );
  }
}
