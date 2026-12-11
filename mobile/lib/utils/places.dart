/// Données de suggestion pour les champs « ville », « lieu » et « université ».
library;

/// Villes du Maroc (les plus utiles aux étudiants en premier : campus, grandes villes).
const moroccanCities = <String>[
  'Benguerir', 'Rabat', 'Casablanca', 'Marrakech', 'Fès', 'Tanger', 'Agadir', 'Meknès', 'Oujda',
  'Kénitra', 'Tétouan', 'Safi', 'El Jadida', 'Mohammedia', 'Salé', 'Témara', 'Khouribga',
  'Béni Mellal', 'Settat', 'Berrechid', 'Ifrane', 'Al Hoceïma', 'Nador', 'Laâyoune', 'Dakhla',
  'Errachidia', 'Ouarzazate', 'Essaouira', 'Taza', 'Khémisset', 'Larache', 'Ksar El Kébir',
  'Guelmim', 'Tiznit', 'Taroudant', 'Inezgane', 'Aït Melloul', 'Berkane', 'Taourirt',
  'Fquih Ben Salah', 'Kelâat Sraghna', 'Youssoufia', 'Chichaoua', 'Sidi Kacem', 'Sidi Slimane',
  'Sidi Bennour', 'Azemmour', 'Bouskoura', 'Dar Bouazza', 'Skhirat', 'Bouznika', 'Benslimane',
  'Tiflet', 'Azrou', 'Midelt', 'Khénifra', 'Sefrou', 'Ouezzane', 'Chefchaouen', 'Fnideq',
  'M\'diq', 'Martil', 'Asilah', 'Zagora', 'Tinghir', 'Boujdour', 'Tan-Tan', 'Smara',
  'Sidi Ifni', 'Oued Zem', 'Jerada', 'Guercif', 'Figuig',
];

/// Lieux de rendez-vous fréquents, rattachés à leur ville.
const meetingPlaces = <String, List<String>>{
  'Benguerir': ['Campus UM6P', 'UM6P – Entrée principale', 'Gare ONCF Benguerir', 'Centre-ville Benguerir', 'Ville Verte'],
  'Rabat': ['Gare Rabat Ville', 'Gare Rabat Agdal', 'Agdal', 'Hay Riad', 'Madinat Al Irfane (ENSIAS, EMI, INPT)', 'Gare routière Kamra', 'Aéroport Rabat-Salé'],
  'Salé': ['Gare Salé Ville', 'Tabriquet', 'Bab Lamrissa'],
  'Casablanca': ['Gare Casa Voyageurs', 'Gare Casa Port', 'Gare Oasis', 'Maârif', 'Twin Center', 'Ain Sebaâ', 'Sidi Maârouf', 'Aéroport Mohammed V', 'Gare routière Ouled Ziane'],
  'Marrakech': ['Gare ONCF Marrakech', 'Guéliz', 'Jemaa el-Fna', 'Bab Doukkala', 'Université Cadi Ayyad', 'Aéroport Marrakech-Ménara', 'Gare routière Bab Doukkala'],
  'Fès': ['Gare ONCF Fès', 'Ville Nouvelle', 'Route d\'Imouzzer', 'Aéroport Fès-Saïss'],
  'Tanger': ['Gare Tanger Ville', 'Boulevard Pasteur', 'Malabata', 'Aéroport Tanger Ibn Battouta'],
  'Agadir': ['Gare routière Agadir', 'Talborjt', 'Université Ibn Zohr', 'Aéroport Agadir Al Massira'],
  'Meknès': ['Gare Meknès Amir Abdelkader', 'Hamria', 'ENSAM Meknès'],
  'Kénitra': ['Gare Kénitra', 'Université Ibn Tofaïl'],
  'El Jadida': ['Gare El Jadida', 'Centre-ville El Jadida'],
  'Settat': ['Gare Settat', 'Université Hassan 1er'],
  'Safi': ['Gare Safi', 'ENSA Safi'],
  'Khouribga': ['Gare Khouribga', 'ENSA Khouribga'],
  'Mohammedia': ['Gare Mohammedia', 'ENSET Mohammedia'],
  'Ifrane': ['Université Al Akhawayn'],
  'Oujda': ['Gare Oujda', 'Université Mohammed Premier'],
};

/// Universités et écoles (champ « Université / campus » du profil).
const schoolNames = <String>[
  'UM6P Benguerir', 'EMINES – UM6P', 'EMI Rabat', 'ENSIAS Rabat', 'INPT Rabat', 'INSEA Rabat',
  'IAV Hassan II', 'ENIM Rabat', 'EHTP Casablanca', 'ENSEM Casablanca', 'Centrale Casablanca',
  'ENSAM Casablanca', 'ENSAM Rabat', 'ENSAM Meknès', 'ENSET Mohammedia', 'ENSA Marrakech',
  'ENSA Safi', 'ENSA Agadir', 'ENSA Tanger', 'ENSA Tétouan', 'ENSA Al Hoceïma', 'ENSA Kénitra',
  'ENSA Fès', 'ENSA Oujda', 'ENSA El Jadida', 'ENSA Berrechid', 'ENSA Khouribga',
  'ENSA Béni Mellal', 'Al Akhawayn (AUI) Ifrane', 'UIR Rabat', 'EMSI Casablanca', 'EMSI Rabat',
  'EMSI Marrakech', 'Université Cadi Ayyad', 'Université Mohammed V', 'Université Hassan II',
];

/// Minuscules sans accents, pour comparer « fes » et « Fès ».
String normalizeText(String s) {
  const from = 'àâäáãåçéèêëíìîïñóòôöõúùûüýÿœæ';
  const to = 'aaaaaaceeeeiiiinooooouuuuyyoa';
  final b = StringBuffer();
  for (final ch in s.toLowerCase().split('')) {
    final i = from.indexOf(ch);
    b.write(i >= 0 ? to[i] : ch);
  }
  return b.toString().replaceAll(RegExp(r"[\-'’]"), ' ').trim();
}

/// Trie les options : début du nom, puis début d'un mot, puis « contient ».
List<String> rankSuggestions(String query, Iterable<String> options, {int limit = 6}) {
  final q = normalizeText(query);
  if (q.isEmpty) return const [];
  final starts = <String>[], wordStarts = <String>[], contains = <String>[];
  final seen = <String>{};
  for (final o in options) {
    if (!seen.add(o)) continue;
    final n = normalizeText(o);
    // Déjà saisi tel quel : inutile de le reproposer (mais « fes » propose « Fès »).
    if (o.toLowerCase() == query.trim().toLowerCase()) continue;
    if (n.startsWith(q)) {
      starts.add(o);
    } else if (n.split(' ').any((w) => w.startsWith(q))) {
      wordStarts.add(o);
    } else if (q.length >= 3 && n.contains(q)) {
      contains.add(o);
    }
  }
  return [...starts, ...wordStarts, ...contains].take(limit).toList();
}

/// Lieux suggérés : ceux de la ville choisie d'abord, puis tous les autres.
List<String> placesFor(String city) {
  final c = normalizeText(city);
  final first = <String>[];
  final rest = <String>[];
  meetingPlaces.forEach((k, v) => (normalizeText(k) == c ? first : rest).addAll(v));
  return [...first, ...rest];
}
