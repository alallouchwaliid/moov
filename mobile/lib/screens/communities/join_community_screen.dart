import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:image_picker/image_picker.dart';

import '../../api/moov_api.dart';
import '../../models/models.dart';
import '../../theme.dart';
import '../../widgets/common.dart';

/// Vérifier son appartenance à une école : email de l'école (code) ou carte étudiant.
class JoinCommunityScreen extends StatefulWidget {
  const JoinCommunityScreen({
    super.key,
    required this.community,
    this.initialEmail,
    this.codeAlreadySent = false,
    this.info,
    this.devCode,
  });
  final Community community;

  /// Email étudiant déjà connu (celui de l'inscription).
  final String? initialEmail;

  /// Le code a déjà été envoyé (à l'inscription) : on ouvre directement la saisie du code.
  final bool codeAlreadySent;
  final String? info;
  final String? devCode;

  @override
  State<JoinCommunityScreen> createState() => _JoinCommunityScreenState();
}

enum _Method { email, card }

class _JoinCommunityScreenState extends State<JoinCommunityScreen> {
  _Method _method = _Method.email;
  final _email = TextEditingController();
  final _code = TextEditingController();
  bool _codeSent = false;
  bool _loading = false;
  String? _info;
  String? _error;
  XFile? _card;

  Community get c => widget.community;

  @override
  void initState() {
    super.initState();
    _email.text = widget.initialEmail ?? '';
    _codeSent = widget.codeAlreadySent;
    _info = widget.info;
    if (widget.devCode != null) _code.text = widget.devCode!;
  }

  @override
  void dispose() {
    _email.dispose();
    _code.dispose();
    super.dispose();
  }

  Future<void> _run(Future<void> Function() action) async {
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
        final email = _email.text.trim();
        if (!email.contains('@')) throw Exception('Saisis ton email de l’école.');
        final res = await MoovApi.requestCommunityCode(c.id, email);
        if (!mounted) return;
        setState(() {
          _codeSent = true;
          _info = res['detail'] as String?;
          // En développement, le serveur renvoie le code pour tester sans boîte mail.
          final dev = res['dev_code'];
          if (dev != null) _code.text = dev.toString();
        });
      });

  Future<void> _confirm() => _run(() async {
        await MoovApi.confirmCommunityCode(c.id, _email.text.trim(), _code.text.trim());
        if (!mounted) return;
        showSnack(context, 'Bienvenue dans la communauté ${c.label} !');
        Navigator.of(context).pop(true);
      });

  Future<void> _pickCard(ImageSource source) async {
    final picked = await ImagePicker().pickImage(source: source, maxWidth: 1600, imageQuality: 85);
    if (picked != null) setState(() => _card = picked);
  }

  Future<void> _sendCard() => _run(() async {
        if (_card == null) throw Exception('Ajoute d’abord la photo de ta carte.');
        await MoovApi.sendStudentCard(c.id, _card!);
        if (!mounted) return;
        showSnack(context, 'Carte envoyée ! Tu seras notifié dès qu’elle sera vérifiée.');
        Navigator.of(context).pop(true);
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
    return Scaffold(
      appBar: AppBar(title: const Text('Rejoindre une école')),
      body: ListView(
        padding: const EdgeInsets.fromLTRB(24, 4, 24, 32),
        children: [
          MoovCard(
            soft: true,
            child: Row(children: [
              const CircleAvatar(radius: 26, backgroundColor: Colors.white, child: Icon(Icons.school, color: MoovColors.blue)),
              const SizedBox(width: 14),
              Expanded(
                child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                  Text(c.label, style: Theme.of(context).textTheme.titleMedium),
                  Text(c.name, style: Theme.of(context).textTheme.bodySmall),
                  Text(c.universityName, style: Theme.of(context).textTheme.bodySmall),
                ]),
              ),
            ]),
          ),
          const SizedBox(height: 6),
          SegmentedButton<_Method>(
            segments: const [
              ButtonSegment(value: _Method.email, label: Text('Email étudiant'), icon: Icon(Icons.mail_outline)),
              ButtonSegment(value: _Method.card, label: Text('Carte étudiant'), icon: Icon(Icons.badge_outlined)),
            ],
            selected: {_method},
            onSelectionChanged: (s) => setState(() {
              _method = s.first;
              _error = null;
            }),
          ),
          const SizedBox(height: 20),
          if (_method == _Method.email) ..._emailSection() else ..._cardSection(),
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
    );
  }

  List<Widget> _emailSection() => [
        Text('Vérifie-toi avec l’email de ton école', style: Theme.of(context).textTheme.titleMedium),
        const SizedBox(height: 6),
        Text(
          c.domains.isEmpty
              ? 'Nous t’enverrons un code à 6 chiffres.'
              : 'Adresses acceptées : ${c.domainsText} (et leurs sous-domaines). Nous t’enverrons un code à 6 chiffres.',
          style: Theme.of(context).textTheme.bodySmall,
        ),
        const SizedBox(height: 16),
        TextField(
          controller: _email,
          enabled: !_codeSent,
          keyboardType: TextInputType.emailAddress,
          autocorrect: false,
          decoration: InputDecoration(
            labelText: 'Email de l’école',
            hintText: c.domains.isEmpty ? 'prenom.nom@ecole.ma' : 'prenom.nom@${c.domains.first}',
            prefixIcon: const Icon(Icons.alternate_email),
          ),
        ),
        const SizedBox(height: 14),
        if (!_codeSent)
          MoovButton(label: 'Recevoir le code', icon: Icons.send_outlined, loading: _loading, onPressed: _sendCode)
        else ...[
          if (_info != null) InfoCallout(icon: Icons.mark_email_read_outlined, text: _info!),
          const SizedBox(height: 14),
          TextField(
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
          ),
          const SizedBox(height: 14),
          MoovButton(label: 'Valider', icon: Icons.check, loading: _loading, onPressed: _confirm),
          TextButton(
            onPressed: _loading
                ? null
                : () => setState(() {
                      _codeSent = false;
                      _code.clear();
                      _info = null;
                    }),
            child: const Text('Changer d’email ou renvoyer un code'),
          ),
          Text('Pense à regarder dans tes spams.', textAlign: TextAlign.center, style: Theme.of(context).textTheme.bodySmall),
        ],
      ];

  List<Widget> _cardSection() => [
        Text('Envoie une photo de ta carte étudiant', style: Theme.of(context).textTheme.titleMedium),
        const SizedBox(height: 6),
        Text(
          'L’équipe MOOV la vérifie sous 48 h. La photo reste privée et est supprimée dès la vérification.',
          style: Theme.of(context).textTheme.bodySmall,
        ),
        const SizedBox(height: 16),
        Row(children: [
          Expanded(
            child: OutlinedButton.icon(
              onPressed: () => _pickCard(ImageSource.camera),
              icon: const Icon(Icons.photo_camera_outlined),
              label: const Text('Photo'),
            ),
          ),
          const SizedBox(width: 12),
          Expanded(
            child: OutlinedButton.icon(
              onPressed: () => _pickCard(ImageSource.gallery),
              icon: const Icon(Icons.photo_library_outlined),
              label: const Text('Galerie'),
            ),
          ),
        ]),
        if (_card != null) ...[
          const SizedBox(height: 12),
          Pill.green('Photo ajoutée : ${_card!.name}', icon: Icons.check),
        ],
        const SizedBox(height: 16),
        const InfoCallout(
          icon: Icons.lightbulb_outline,
          text: 'Cadre bien la carte, sans reflet : ton nom, l’école et l’année universitaire doivent être lisibles.',
        ),
        const SizedBox(height: 16),
        MoovButton(label: 'Envoyer ma carte', icon: Icons.upload_outlined, loading: _loading, onPressed: _sendCard),
      ];
}
