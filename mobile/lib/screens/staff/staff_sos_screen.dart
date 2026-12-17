import 'package:flutter/material.dart';

import '../../api/moov_api.dart';
import '../../models/support_models.dart';
import '../../theme.dart';
import '../../widgets/common.dart';
import 'staff_common.dart';
import 'staff_user_screen.dart';

const _actions = {
  'police': 'A appelé la police (19)',
  'gendarmerie': 'A appelé la gendarmerie (177)',
  'secours': 'A appelé les secours (15)',
  'sms': 'A envoyé sa position par SMS',
  'whatsapp': 'A envoyé sa position par WhatsApp',
  'equipe': "A demandé l'équipe MOOV",
};

/// Alertes SOS : rappeler la personne, voir sa position, marquer l'alerte comme traitée.
class StaffSosScreen extends StatefulWidget {
  const StaffSosScreen({super.key});

  @override
  State<StaffSosScreen> createState() => _StaffSosScreenState();
}

class _StaffSosScreenState extends State<StaffSosScreen> {
  String _filter = 'open';

  Future<void> _handle(SosItem s, VoidCallback reload) async {
    final note = await askText(context,
        title: s.handled ? 'Modifier le suivi' : 'Marquer comme traitée',
        hint: 'Ce qui a été fait (rappel, police prévenue…)',
        initial: s.note,
        confirm: 'Enregistrer',
        required: true,
        suggestions: const ['Rappelé(e), tout va bien', 'Fausse manipulation', 'Police prévenue']);
    if (note == null) return;
    try {
      await MoovApi.staffUpdateSos(s.id, handled: true, note: note);
      if (mounted) showSnack(context, 'Alerte marquée comme traitée.');
      reload();
    } catch (e) {
      if (mounted) showSnack(context, e.toString(), error: true);
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Alertes SOS')),
      body: StaffList<SosItem>(
        key: ValueKey(_filter),
        load: () => MoovApi.staffSos(handled: _filter == 'open' ? false : null),
        emptyIcon: Icons.health_and_safety_outlined,
        emptyTitle: _filter == 'open' ? 'Aucune alerte en cours' : 'Aucune alerte',
        header: FilterChips(
          value: _filter,
          onChanged: (v) => setState(() => _filter = v),
          options: const [('open', 'À traiter'), ('all', 'Toutes')],
        ),
        itemBuilder: (context, s, reload) => MoovCard(
          highlight: !s.handled,
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Row(children: [
              Icon(Icons.sos, color: s.handled ? MoovColors.muted : MoovColors.red, size: 30),
              const SizedBox(width: 10),
              Expanded(
                child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                  Text(s.user.fullName, style: const TextStyle(fontWeight: FontWeight.w800, fontSize: 16)),
                  Text(formatWhen(s.createdAt), style: Theme.of(context).textTheme.bodySmall),
                ]),
              ),
              s.handled
                  ? const Pill.green('Traitée', icon: Icons.check)
                  : const Pill('À traiter', icon: Icons.priority_high, color: MoovColors.red, background: MoovColors.redSoft),
            ]),
            const SizedBox(height: 8),
            if (s.action.isNotEmpty) Text(_actions[s.action] ?? s.action, style: const TextStyle(color: MoovColors.red)),
            infoRow(Icons.route, 'Trajet · ${formatWhen(s.trip.departureTime)}', s.trip.route),
            if (s.trip.driver != null)
              infoRow(Icons.directions_car_outlined, 'Conducteur${s.trip.vehicle.isEmpty ? '' : ' · ${s.trip.vehicle}'}',
                  s.trip.driver!.fullName,
                  onTap: () => Navigator.of(context)
                      .push(MaterialPageRoute(builder: (_) => StaffUserScreen(userId: s.trip.driver!.id)))),
            if (s.passengers.isNotEmpty)
              infoRow(Icons.groups_outlined, 'Passagers', s.passengers.map((p) => p.fullName).join(', ')),
            if (s.note.isNotEmpty) infoRow(Icons.notes, 'Suivi', s.note, color: MoovColors.green),
            const SizedBox(height: 8),
            Wrap(spacing: 8, runSpacing: 8, children: [
              FilledButton.icon(
                onPressed: () => callPhone(context, s.user.phone),
                icon: const Icon(Icons.call),
                label: Text('Appeler ${s.user.firstName}'),
                style: FilledButton.styleFrom(backgroundColor: MoovColors.red),
              ),
              OutlinedButton.icon(
                onPressed: s.mapUrl.isEmpty ? null : () => openLink(context, s.mapUrl),
                icon: const Icon(Icons.location_on_outlined),
                label: Text(s.mapUrl.isEmpty ? 'Position inconnue' : 'Voir la position'),
              ),
              OutlinedButton.icon(
                onPressed: () => _handle(s, reload),
                icon: const Icon(Icons.check),
                label: Text(s.handled ? 'Modifier le suivi' : 'Marquer traitée'),
              ),
            ]),
          ]),
        ),
      ),
    );
  }
}
