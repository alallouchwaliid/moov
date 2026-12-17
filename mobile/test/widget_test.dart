import 'package:flutter_test/flutter_test.dart';
import 'package:intl/date_symbol_data_local.dart';
import 'package:moov/utils/format.dart';

void main() {
  setUpAll(() => initializeDateFormatting('fr_FR'));

  test('formatPrice affiche les dirhams sans décimales inutiles', () {
    expect(formatPrice(150), '150 MAD');
    expect(formatPrice(72.5), '72,50 MAD');
  });

  test('formatDuration', () {
    final start = DateTime(2026, 10, 9, 8);
    expect(formatDuration(start, DateTime(2026, 10, 9, 11, 30)), '3 h 30');
    expect(formatDuration(start, DateTime(2026, 10, 9, 8, 45)), '45 min');
  });

  test('plural', () {
    expect(plural(1, 'place'), '1 place');
    expect(plural(3, 'place'), '3 places');
  });

  test("l'arrivée le lendemain affiche aussi le jour", () {
    final start = DateTime(2026, 12, 17, 23);
    final end = DateTime(2026, 12, 18, 1);
    expect(arrivalDayLabel(start, end), 'Ven. 18 déc.');
    expect(formatTripWhen(start, end), 'Jeu. 17 déc. 2026 · 23:00 → Ven. 18 déc. 01:00');
    expect(formatDuration(start, end), '2 h');
  });

  test("l'arrivée le même jour n'affiche que l'heure", () {
    final start = DateTime(2026, 12, 17, 8);
    final end = DateTime(2026, 12, 17, 11, 30);
    expect(arrivalDayLabel(start, end), isNull);
    expect(formatTripWhen(start, end), 'Jeu. 17 déc. 2026 · 08:00–11:30');
  });
}
