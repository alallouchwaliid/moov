import 'package:flutter/material.dart';
import 'package:url_launcher/url_launcher.dart';

import '../../theme.dart';
import '../../utils/format.dart';
import '../../widgets/common.dart';

/// Liste chargée depuis le serveur, avec chargement, erreur, liste vide et « tirer pour actualiser ».
class StaffList<T> extends StatefulWidget {
  const StaffList({
    super.key,
    required this.load,
    required this.itemBuilder,
    required this.emptyTitle,
    this.emptyIcon = Icons.inbox_outlined,
    this.header,
  });

  final Future<List<T>> Function() load;
  final Widget Function(BuildContext context, T item, VoidCallback reload) itemBuilder;
  final String emptyTitle;
  final IconData emptyIcon;
  final Widget? header;

  @override
  State<StaffList<T>> createState() => StaffListState<T>();
}

class StaffListState<T> extends State<StaffList<T>> {
  List<T>? _items;
  String? _error;

  @override
  void initState() {
    super.initState();
    reload();
  }

  Future<void> reload() async {
    setState(() => _error = null);
    try {
      final items = await widget.load();
      if (mounted) setState(() => _items = items);
    } catch (e) {
      if (mounted) setState(() => _error = e.toString());
    }
  }

  @override
  Widget build(BuildContext context) {
    final items = _items;
    if (_error != null) return ErrorView(message: _error!, onRetry: reload);
    if (items == null) return const Loading();
    return RefreshIndicator(
      onRefresh: reload,
      child: ListView(
        padding: const EdgeInsets.fromLTRB(20, 8, 20, 32),
        children: [
          if (widget.header != null) widget.header!,
          if (items.isEmpty)
            Padding(
              padding: const EdgeInsets.only(top: 48),
              child: EmptyState(icon: widget.emptyIcon, title: widget.emptyTitle),
            )
          else
            for (final item in items)
              Padding(
                padding: const EdgeInsets.only(bottom: 12),
                child: widget.itemBuilder(context, item, reload),
              ),
        ],
      ),
    );
  }
}

/// Rangée de filtres (puces) en haut d'une liste.
class FilterChips extends StatelessWidget {
  const FilterChips({super.key, required this.options, required this.value, required this.onChanged});

  final List<(String, String)> options;
  final String value;
  final ValueChanged<String> onChanged;

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.only(bottom: 12),
      child: Wrap(spacing: 8, runSpacing: 8, children: [
        for (final (v, label) in options)
          ChoiceChip(label: Text(label), selected: v == value, onSelected: (_) => onChanged(v)),
      ]),
    );
  }
}

String formatWhen(DateTime? d) => d == null ? '' : '${formatDayShort(d)} · ${formatTime(d)}';

Future<void> callPhone(BuildContext context, String phone) async {
  if (phone.isEmpty) {
    showSnack(context, 'Numéro non renseigné.', error: true);
    return;
  }
  await launchUrl(Uri(scheme: 'tel', path: phone));
}

Future<void> openLink(BuildContext context, String url) async {
  if (url.isEmpty || !await launchUrl(Uri.parse(url), mode: LaunchMode.externalApplication)) {
    if (context.mounted) showSnack(context, 'Impossible d’ouvrir le lien.', error: true);
  }
}

/// Demande une confirmation (et éventuellement un texte) avant une action de l'équipe.
Future<String?> askText(BuildContext context,
    {required String title, String hint = '', String initial = '', String confirm = 'Valider',
    List<String> suggestions = const [], bool required = false}) {
  final controller = TextEditingController(text: initial);
  return showDialog<String>(
    context: context,
    builder: (ctx) => StatefulBuilder(
      builder: (ctx, setState) => AlertDialog(
        title: Text(title),
        content: Column(mainAxisSize: MainAxisSize.min, crossAxisAlignment: CrossAxisAlignment.start, children: [
          if (suggestions.isNotEmpty)
            Wrap(spacing: 6, runSpacing: 6, children: [
              for (final s in suggestions)
                ActionChip(label: Text(s), onPressed: () => setState(() => controller.text = s)),
            ]),
          const SizedBox(height: 8),
          TextField(controller: controller, maxLines: 3, decoration: InputDecoration(hintText: hint)),
        ]),
        actions: [
          TextButton(onPressed: () => Navigator.pop(ctx), child: const Text('Annuler')),
          FilledButton(
            onPressed: () {
              if (required && controller.text.trim().isEmpty) return;
              Navigator.pop(ctx, controller.text.trim());
            },
            child: Text(confirm),
          ),
        ],
      ),
    ),
  );
}

/// Petit bloc « titre / valeur » des fiches de l'équipe.
Widget infoRow(IconData icon, String label, String value, {VoidCallback? onTap, Color? color}) => ListTile(
      dense: true,
      contentPadding: EdgeInsets.zero,
      leading: Icon(icon, color: color ?? MoovColors.blue),
      title: Text(value.isEmpty ? '—' : value, style: const TextStyle(fontWeight: FontWeight.w600)),
      subtitle: Text(label),
      trailing: onTap == null ? null : const Icon(Icons.chevron_right),
      onTap: onTap,
    );
