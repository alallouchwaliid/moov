import 'package:flutter/material.dart';

import '../theme.dart';
import '../utils/places.dart';

/// Champ texte qui propose des suggestions pendant la frappe
/// (ex. « ben » → « Benguerir »). Accepte aussi une saisie libre.
class SuggestField extends StatefulWidget {
  const SuggestField({
    super.key,
    required this.controller,
    required this.options,
    this.label,
    this.hint,
    this.icon,
    this.suggestionIcon = Icons.location_city_outlined,
    this.validator,
    this.textInputAction,
    this.onSubmitted,
    this.capitalize = true,
    this.suffix,
  });

  final TextEditingController controller;

  /// Liste complète des options (appelée à chaque frappe : peut dépendre d'un autre champ).
  final Iterable<String> Function() options;
  final String? label;
  final String? hint;
  final IconData? icon;
  final IconData suggestionIcon;
  final String? Function(String?)? validator;
  final TextInputAction? textInputAction;
  final ValueChanged<String>? onSubmitted;
  final bool capitalize;
  final Widget? suffix;

  @override
  State<SuggestField> createState() => _SuggestFieldState();
}

class _SuggestFieldState extends State<SuggestField> {
  final _focus = FocusNode();

  @override
  void dispose() {
    _focus.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return RawAutocomplete<String>(
      textEditingController: widget.controller,
      focusNode: _focus,
      optionsBuilder: (value) => rankSuggestions(value.text, widget.options()),
      onSelected: (v) {
        widget.controller.text = v;
        widget.controller.selection = TextSelection.collapsed(offset: v.length);
      },
      fieldViewBuilder: (context, controller, focusNode, onFieldSubmitted) => TextFormField(
        controller: controller,
        focusNode: focusNode,
        textCapitalization: widget.capitalize ? TextCapitalization.words : TextCapitalization.none,
        textInputAction: widget.textInputAction,
        validator: widget.validator,
        onFieldSubmitted: (v) {
          onFieldSubmitted();
          widget.onSubmitted?.call(v);
        },
        decoration: InputDecoration(
          labelText: widget.label,
          hintText: widget.hint,
          prefixIcon: widget.icon == null ? null : Icon(widget.icon),
          suffixIcon: widget.suffix,
        ),
      ),
      optionsViewBuilder: (context, onSelected, options) {
        final query = widget.controller.text;
        return Align(
          alignment: Alignment.topLeft,
          child: Padding(
            padding: const EdgeInsets.only(top: 4),
            child: Material(
              elevation: 6,
              color: Colors.white,
              borderRadius: BorderRadius.circular(16),
              clipBehavior: Clip.antiAlias,
              child: ConstrainedBox(
                constraints: BoxConstraints(
                  maxHeight: 280,
                  maxWidth: MediaQuery.sizeOf(context).width - 40,
                ),
                child: ListView.separated(
                  padding: const EdgeInsets.symmetric(vertical: 6),
                  shrinkWrap: true,
                  itemCount: options.length,
                  separatorBuilder: (_, __) => const Divider(height: 1, indent: 52, color: MoovColors.line),
                  itemBuilder: (context, i) {
                    final option = options.elementAt(i);
                    final highlighted = AutocompleteHighlightedOption.of(context) == i;
                    return InkWell(
                      onTap: () => onSelected(option),
                      child: Container(
                        color: highlighted ? MoovColors.soft : null,
                        padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
                        child: Row(children: [
                          Icon(widget.suggestionIcon, size: 20, color: MoovColors.blue),
                          const SizedBox(width: 16),
                          Expanded(child: _HighlightedText(option, query)),
                        ]),
                      ),
                    );
                  },
                ),
              ),
            ),
          ),
        );
      },
    );
  }
}

/// Met en gras la partie qui correspond à la saisie.
class _HighlightedText extends StatelessWidget {
  const _HighlightedText(this.text, this.query);

  final String text;
  final String query;

  @override
  Widget build(BuildContext context) {
    const base = TextStyle(fontSize: 15, color: MoovColors.navy);
    final q = normalizeText(query);
    final n = normalizeText(text);
    // normalizeText garde la même longueur (1 caractère → 1 caractère), sauf les espaces de bord.
    final start = q.isEmpty || n.length != text.trim().length ? -1 : n.indexOf(q);
    if (start < 0) return Text(text, style: base, maxLines: 1, overflow: TextOverflow.ellipsis);
    final end = start + q.length;
    return Text.rich(
      TextSpan(style: base, children: [
        TextSpan(text: text.substring(0, start)),
        TextSpan(text: text.substring(start, end), style: const TextStyle(fontWeight: FontWeight.w700, color: MoovColors.blue)),
        TextSpan(text: text.substring(end)),
      ]),
      maxLines: 1,
      overflow: TextOverflow.ellipsis,
    );
  }
}
