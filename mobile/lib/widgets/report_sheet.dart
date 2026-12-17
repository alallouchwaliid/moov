import 'package:flutter/material.dart';

import '../api/moov_api.dart';
import '../models/support_models.dart';
import '../theme.dart';
import 'common.dart';

/// Fenêtre « Signaler » / « Nouvelle demande » : motif + message, envoyée à l'équipe MOOV.
/// [kind] : 'user' (signaler un membre), 'trip' (signaler un trajet) ou 'support' (aide).
Future<bool> showReportSheet(BuildContext context,
    {required String kind, required String title, int? targetUserId, int? tripId}) async {
  final sent = await showModalBottomSheet<bool>(
    context: context,
    isScrollControlled: true,
    showDragHandle: true,
    builder: (_) => _ReportSheet(kind: kind, title: title, targetUserId: targetUserId, tripId: tripId),
  );
  if (sent == true && context.mounted) {
    showSnack(context, kind == 'support'
        ? 'Demande envoyée. Suis la réponse dans « Aide et réclamations ».'
        : "Merci, le signalement a été transmis à l'équipe MOOV.");
  }
  return sent == true;
}

class _ReportSheet extends StatefulWidget {
  const _ReportSheet({required this.kind, required this.title, this.targetUserId, this.tripId});

  final String kind;
  final String title;
  final int? targetUserId;
  final int? tripId;

  @override
  State<_ReportSheet> createState() => _ReportSheetState();
}

class _ReportSheetState extends State<_ReportSheet> {
  final _message = TextEditingController();
  String? _category;
  bool _sending = false;

  @override
  void dispose() {
    _message.dispose();
    super.dispose();
  }

  Future<void> _send() async {
    if (_category == null) {
      showSnack(context, 'Choisis un motif.', error: true);
      return;
    }
    if (_message.text.trim().length < 10) {
      showSnack(context, 'Décris le problème en quelques mots (10 caractères minimum).', error: true);
      return;
    }
    setState(() => _sending = true);
    try {
      await MoovApi.sendComplaint(
        kind: widget.kind,
        category: _category!,
        message: _message.text.trim(),
        targetUserId: widget.targetUserId,
        tripId: widget.tripId,
      );
      if (mounted) Navigator.pop(context, true);
    } catch (e) {
      if (mounted) showSnack(context, e.toString(), error: true);
    } finally {
      if (mounted) setState(() => _sending = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final categories = complaintCategories[widget.kind] ?? const [];
    return Padding(
      padding: EdgeInsets.fromLTRB(24, 0, 24, 24 + MediaQuery.of(context).viewInsets.bottom),
      child: SingleChildScrollView(
        child: Column(crossAxisAlignment: CrossAxisAlignment.start, mainAxisSize: MainAxisSize.min, children: [
          Text(widget.title, style: Theme.of(context).textTheme.titleLarge),
          const SizedBox(height: 4),
          Text(
            widget.kind == 'support'
                ? "L'équipe MOOV te répond dans l'application."
                : "Ton signalement reste confidentiel : la personne n'est pas prévenue.",
            style: const TextStyle(color: MoovColors.muted),
          ),
          const SizedBox(height: 16),
          const Text('Motif', style: TextStyle(fontWeight: FontWeight.w700)),
          const SizedBox(height: 8),
          Wrap(spacing: 8, runSpacing: 8, children: [
            for (final (value, label) in categories)
              ChoiceChip(
                label: Text(label),
                selected: _category == value,
                onSelected: (_) => setState(() => _category = value),
              ),
          ]),
          const SizedBox(height: 16),
          TextField(
            controller: _message,
            maxLines: 4,
            maxLength: 2000,
            decoration: const InputDecoration(labelText: 'Que s’est-il passé ?', alignLabelWithHint: true),
          ),
          const SizedBox(height: 8),
          MoovButton(label: 'Envoyer', icon: Icons.send, loading: _sending, onPressed: _sending ? null : _send),
        ]),
      ),
    );
  }
}
