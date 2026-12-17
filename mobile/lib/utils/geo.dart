import 'dart:convert';

import 'package:flutter/foundation.dart' show kIsWeb;
import 'package:geolocator/geolocator.dart';
import 'package:http/http.dart' as http;
import 'package:latlong2/latlong.dart';

/// Point choisi sur la carte.
class PickedPlace {
  const PickedPlace(this.point, this.label);

  final LatLng point;
  final String label;
}

/// RÃ©sultat de recherche d'adresse.
class GeoResult {
  const GeoResult(this.point, this.name, this.detail);

  final LatLng point;
  final String name;
  final String detail;
}

/// Benguerir (campus UM6P), point de dÃ©part par dÃ©faut de la carte.
const defaultCenter = LatLng(32.2280, -7.9410);

/// Fond « Plan » : serveur OpenStreetMap Allemagne (gratuit, sans clé, rapide, détaillé au Maroc),
/// avec Esri en secours. À éviter : tile.openstreetmap.org (bloque les applis),
/// CARTO (clé obligatoire), OSM France (trop lent).
const osmTiles = 'https://tile.openstreetmap.de/{z}/{x}/{y}.png';
const osmSubdomains = <String>[];
const osmFallbackTiles = 'https://server.arcgisonline.com/ArcGIS/rest/services/World_Street_Map/MapServer/tile/{z}/{y}/{x}';
const mapAttribution = 'OpenStreetMap';

/// Fond « Satellite » : Esri World Imagery (gratuit, sans clé).
const satelliteTiles = 'https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}';
const satelliteAttribution = 'Esri, Maxar, Earthstar Geographics';

const osmUserAgentPackage = 'ma.moov.moov';

/// Arrondi Ã  6 dÃ©cimales (â‰ˆ 10 cm), le format attendu par l'API.
double round6(double v) => double.parse(v.toStringAsFixed(6));

/// GÃ©ocodage via Nominatim (OpenStreetMap). Usage modÃ©rÃ© : 1 requÃªte / action utilisateur.
class Geocoder {
  static const _host = 'nominatim.openstreetmap.org';

  static Map<String, String> get _headers => {
        'Accept-Language': 'fr',
        // Les navigateurs interdisent de modifier le User-Agent : on ne l'envoie que sur mobile.
        if (!kIsWeb) 'User-Agent': 'MOOV-covoiturage/1.0',
      };

  static Future<List<GeoResult>> search(String query, {int limit = 5}) async {
    final q = query.trim();
    if (q.length < 2) return const [];
    try {
      final uri = Uri.https(_host, '/search', {
        'q': q,
        'format': 'jsonv2',
        'countrycodes': 'ma',
        'limit': '$limit',
      });
      final res = await http.get(uri, headers: _headers).timeout(const Duration(seconds: 10));
      if (res.statusCode != 200) return const [];
      final list = jsonDecode(utf8.decode(res.bodyBytes)) as List<dynamic>;
      return list.map((e) {
        final m = e as Map<String, dynamic>;
        final display = (m['display_name'] as String? ?? '').split(', ');
        final name = (m['name'] as String?)?.isNotEmpty == true ? m['name'] as String : display.first;
        return GeoResult(
          LatLng(double.parse(m['lat'] as String), double.parse(m['lon'] as String)),
          name,
          display.skip(1).take(3).join(', '),
        );
      }).toList();
    } catch (_) {
      return const [];
    }
  }

  /// Nom lisible d'un point (Â« Gare ONCF, Benguerir Â»), ou null si indisponible.
  static Future<String?> reverse(LatLng p) async {
    try {
      final uri = Uri.https(_host, '/reverse', {
        'lat': '${p.latitude}',
        'lon': '${p.longitude}',
        'format': 'jsonv2',
        'zoom': '18',
      });
      final res = await http.get(uri, headers: _headers).timeout(const Duration(seconds: 10));
      if (res.statusCode != 200) return null;
      final m = jsonDecode(utf8.decode(res.bodyBytes)) as Map<String, dynamic>;
      final a = (m['address'] as Map<String, dynamic>?) ?? const {};
      final name = m['name'] as String?;
      final street = [a['house_number'], a['road']].whereType<String>().join(' ');
      final area = (a['suburb'] ?? a['neighbourhood'] ?? a['quarter']) as String?;
      final city = (a['city'] ?? a['town'] ?? a['village']) as String?;
      final parts = <String>[
        if (name != null && name.isNotEmpty) name,
        if (street.isNotEmpty && street != name) street,
        if ((name == null || name.isEmpty) && area != null) area,
        if (city != null) city,
      ];
      return parts.isEmpty ? null : parts.take(3).join(', ');
    } catch (_) {
      return null;
    }
  }
}

/// Position actuelle de l'utilisateur, ou un message d'erreur lisible.
class MyLocation {
  const MyLocation._(this.point, this.error);

  final LatLng? point;
  final String? error;

  static Future<MyLocation> get() async {
    try {
      if (!await Geolocator.isLocationServiceEnabled()) {
        return const MyLocation._(null, 'La localisation (GPS) est désactivée sur votre appareil.');
      }
      var perm = await Geolocator.checkPermission();
      if (perm == LocationPermission.denied) perm = await Geolocator.requestPermission();
      if (perm == LocationPermission.denied) {
        return const MyLocation._(null, 'Autorisez MOOV à accéder à votre position.');
      }
      if (perm == LocationPermission.deniedForever) {
        return MyLocation._(
            null,
            kIsWeb
                ? 'Position refusée : autorisez-la dans les réglages du navigateur (icône à gauche de l’adresse).'
                : 'Position refusée : autorisez-la dans les réglages du téléphone.');
      }
      final p = await Geolocator.getCurrentPosition(
        locationSettings: const LocationSettings(accuracy: LocationAccuracy.high, timeLimit: Duration(seconds: 15)),
      );
      return MyLocation._(LatLng(p.latitude, p.longitude), null);
    } catch (_) {
      // Délai dépassé ou GPS indisponible : on tente la dernière position connue.
      try {
        final last = kIsWeb ? null : await Geolocator.getLastKnownPosition();
        if (last != null) return MyLocation._(LatLng(last.latitude, last.longitude), null);
      } catch (_) {}
      return const MyLocation._(null, 'Position introuvable. Réessayez à l’extérieur ou placez l’épingle à la main.');
    }
  }
}

/// Itinéraire routier entre deux points (OSRM, service gratuit d'OpenStreetMap, sans clé).
class RoadRoute {
  const RoadRoute(this.points, this.meters, this.seconds);

  final List<LatLng> points;
  final double meters;
  final double seconds;

  static Future<RoadRoute?> between(LatLng from, LatLng to) async {
    try {
      final uri = Uri.https('router.project-osrm.org',
          '/route/v1/driving/${from.longitude},${from.latitude};${to.longitude},${to.latitude}',
          {'overview': 'full', 'geometries': 'geojson'});
      final res = await http.get(uri).timeout(const Duration(seconds: 12));
      if (res.statusCode != 200) return null;
      final routes = (jsonDecode(res.body) as Map<String, dynamic>)['routes'] as List<dynamic>?;
      if (routes == null || routes.isEmpty) return null;
      final r = routes.first as Map<String, dynamic>;
      final coords = (r['geometry'] as Map<String, dynamic>)['coordinates'] as List<dynamic>;
      return RoadRoute(
        [for (final c in coords) LatLng((c[1] as num).toDouble(), (c[0] as num).toDouble())],
        (r['distance'] as num).toDouble(),
        (r['duration'] as num).toDouble(),
      );
    } catch (_) {
      return null;
    }
  }
}

