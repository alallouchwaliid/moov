import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter_map/flutter_map.dart';
import 'package:latlong2/latlong.dart';

import '../../theme.dart';
import '../../utils/geo.dart';
import '../../widgets/common.dart';

/// Choisir un lieu sur la carte : on déplace la carte sous l'épingle centrale
/// (ou on touche la carte), puis on confirme. Renvoie un [PickedPlace].
class MapPickerScreen extends StatefulWidget {
  const MapPickerScreen({
    super.key,
    required this.title,
    this.initial,
    this.searchHint = '',
    this.city = '',
  });

  final String title;

  /// Point déjà choisi (réouverture).
  final LatLng? initial;

  /// Texte du champ (ex. « Gare ONCF ») : sert à centrer la carte au départ.
  final String searchHint;

  /// Ville du trajet : sert à centrer la carte au départ.
  final String city;

  @override
  State<MapPickerScreen> createState() => _MapPickerScreenState();
}

class _MapPickerScreenState extends State<MapPickerScreen> {
  final _map = MapController();
  final _search = TextEditingController();
  late LatLng _center = widget.initial ?? defaultCenter;
  String? _label;
  bool _resolving = false;
  bool _moving = false;
  Timer? _debounce;
  List<GeoResult> _results = const [];
  bool _searching = false;
  int _reverseToken = 0;
  bool _satellite = false;
  LatLng? _me; // position de l'utilisateur (point bleu)
  bool _locating = false;

  @override
  void initState() {
    super.initState();
    if (widget.initial != null) {
      _resolve(widget.initial!);
    } else {
      _locateStart();
    }
  }

  @override
  void dispose() {
    _debounce?.cancel();
    _search.dispose();
    super.dispose();
  }

  /// Centre la carte sur le lieu tapé dans le formulaire, sinon sur la ville.
  Future<void> _locateStart() async {
    final city = widget.city.trim();
    final place = widget.searchHint.trim();
    List<GeoResult> found = const [];
    if (place.isNotEmpty) found = await Geocoder.search(city.isEmpty ? place : '$place, $city', limit: 1);
    if (found.isEmpty && city.isNotEmpty) found = await Geocoder.search(city, limit: 1);
    if (!mounted) return;
    if (found.isNotEmpty) {
      _moveTo(found.first.point, zoom: place.isNotEmpty ? 16 : 14);
    } else if (city.isEmpty && place.isEmpty) {
      // Aucune ville saisie : on part de la position de l'utilisateur.
      await _goToMyLocation(silent: true);
      if (_me == null && mounted) _resolve(_center);
    } else {
      _resolve(_center);
    }
  }

  /// Affiche le point bleu et place l'épingle sur la position de l'utilisateur.
  Future<void> _goToMyLocation({bool silent = false}) async {
    if (_locating) return;
    setState(() => _locating = true);
    final loc = await MyLocation.get();
    if (!mounted) return;
    setState(() {
      _locating = false;
      if (loc.point != null) _me = loc.point;
    });
    if (loc.point != null) {
      _moveTo(loc.point!, zoom: 17);
    } else if (!silent) {
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(loc.error!)));
    }
  }

  void _moveTo(LatLng p, {double zoom = 16}) {
    _map.move(p, zoom);
    setState(() => _center = p);
    _resolve(p);
  }

  /// Nom de l'adresse sous l'épingle (après une courte pause du mouvement).
  void _resolve(LatLng p) {
    _debounce?.cancel();
    setState(() => _resolving = true);
    _debounce = Timer(const Duration(milliseconds: 700), () async {
      final token = ++_reverseToken;
      final name = await Geocoder.reverse(p);
      if (!mounted || token != _reverseToken) return;
      setState(() {
        _label = name;
        _resolving = false;
      });
    });
  }

  Future<void> _runSearch() async {
    FocusScope.of(context).unfocus();
    final q = _search.text.trim();
    if (q.isEmpty) return;
    setState(() => _searching = true);
    final city = widget.city.trim();
    var res = await Geocoder.search(city.isEmpty ? q : '$q, $city');
    if (res.isEmpty && city.isNotEmpty) res = await Geocoder.search(q);
    if (!mounted) return;
    setState(() {
      _results = res;
      _searching = false;
    });
    if (res.isEmpty) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('Aucun lieu trouvé. Déplacez la carte pour placer l’épingle.')),
      );
    }
  }

  void _confirm() {
    final label = _label ??
        '${_center.latitude.toStringAsFixed(5)}, ${_center.longitude.toStringAsFixed(5)}';
    Navigator.pop(context, PickedPlace(LatLng(round6(_center.latitude), round6(_center.longitude)), label));
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: Text(widget.title)),
      body: Stack(
        children: [
          FlutterMap(
            mapController: _map,
            options: MapOptions(
              initialCenter: _center,
              initialZoom: widget.initial != null ? 16 : 13,
              minZoom: 5,
              maxZoom: 19,
              interactionOptions: const InteractionOptions(flags: InteractiveFlag.all & ~InteractiveFlag.rotate),
              onTap: (_, p) => _moveTo(p, zoom: _map.camera.zoom),
              onPositionChanged: (camera, hasGesture) {
                if (!hasGesture) return;
                _center = camera.center;
                if (!_moving) setState(() => _moving = true);
                _debounce?.cancel();
                _debounce = Timer(const Duration(milliseconds: 400), () {
                  if (!mounted) return;
                  setState(() => _moving = false);
                  _resolve(_center);
                });
              },
            ),
            children: [
              _satellite
                  ? TileLayer(
                      key: const ValueKey('sat'),
                      urlTemplate: satelliteTiles,
                      maxNativeZoom: 18,
                      userAgentPackageName: osmUserAgentPackage,
                    )
                  : TileLayer(
                      key: const ValueKey('plan'),
                      urlTemplate: osmTiles,
                      subdomains: osmSubdomains,
                      fallbackUrl: osmFallbackTiles,
                      maxNativeZoom: 19,
                      userAgentPackageName: osmUserAgentPackage,
                    ),
              if (_me != null)
                MarkerLayer(markers: [
                  Marker(
                    point: _me!,
                    width: 26,
                    height: 26,
                    child: Container(
                      decoration: BoxDecoration(
                        color: const Color(0xFF1A73E8),
                        shape: BoxShape.circle,
                        border: Border.all(color: Colors.white, width: 3),
                        boxShadow: const [BoxShadow(color: Color(0x551A73E8), blurRadius: 12, spreadRadius: 6)],
                      ),
                    ),
                  ),
                ]),
              SimpleAttributionWidget(source: Text(_satellite ? satelliteAttribution : mapAttribution)),
            ],
          ),
          // Épingle fixe au centre : la pointe désigne le lieu.
          IgnorePointer(
            child: Center(
              child: AnimatedPadding(
                duration: const Duration(milliseconds: 150),
                padding: EdgeInsets.only(bottom: _moving ? 62 : 48),
                child: const Icon(Icons.location_on, size: 52, color: MoovColors.red,
                    shadows: [Shadow(blurRadius: 6, color: Colors.black26, offset: Offset(0, 2))]),
              ),
            ),
          ),
          IgnorePointer(
            child: Center(
              child: Container(
                width: 8,
                height: 8,
                decoration: BoxDecoration(color: MoovColors.navy.withValues(alpha: .5), shape: BoxShape.circle),
              ),
            ),
          ),
          // Barre de recherche + résultats.
          Positioned(
            left: 12,
            right: 12,
            top: 12,
            child: Material(
              elevation: 4,
              borderRadius: BorderRadius.circular(16),
              color: Colors.white,
              clipBehavior: Clip.antiAlias,
              child: Column(mainAxisSize: MainAxisSize.min, children: [
                TextField(
                  controller: _search,
                  textInputAction: TextInputAction.search,
                  onSubmitted: (_) => _runSearch(),
                  decoration: InputDecoration(
                    hintText: 'Rechercher une adresse, une gare…',
                    border: InputBorder.none,
                    enabledBorder: InputBorder.none,
                    focusedBorder: InputBorder.none,
                    filled: false,
                    prefixIcon: const Icon(Icons.search),
                    suffixIcon: _searching
                        ? const Padding(
                            padding: EdgeInsets.all(14),
                            child: SizedBox(width: 18, height: 18, child: CircularProgressIndicator(strokeWidth: 2)),
                          )
                        : IconButton(icon: const Icon(Icons.arrow_forward), onPressed: _runSearch),
                  ),
                ),
                if (_results.isNotEmpty) ...[
                  const Divider(height: 1, color: MoovColors.line),
                  ConstrainedBox(
                    constraints: const BoxConstraints(maxHeight: 240),
                    child: ListView(
                      shrinkWrap: true,
                      padding: EdgeInsets.zero,
                      children: [
                        for (final r in _results)
                          ListTile(
                            dense: true,
                            leading: const Icon(Icons.place_outlined, color: MoovColors.blue),
                            title: Text(r.name, maxLines: 1, overflow: TextOverflow.ellipsis),
                            subtitle: Text(r.detail, maxLines: 1, overflow: TextOverflow.ellipsis),
                            onTap: () {
                              setState(() => _results = const []);
                              _moveTo(r.point);
                            },
                          ),
                      ],
                    ),
                  ),
                ],
              ]),
            ),
          ),
          // Bascule Plan / Satellite.
          Positioned(
            right: 12,
            top: _results.isEmpty ? 80 : 330,
            child: Material(
              elevation: 4,
              color: Colors.white,
              borderRadius: BorderRadius.circular(14),
              child: InkWell(
                borderRadius: BorderRadius.circular(14),
                onTap: () => setState(() => _satellite = !_satellite),
                child: Padding(
                  padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 10),
                  child: Row(mainAxisSize: MainAxisSize.min, children: [
                    Icon(_satellite ? Icons.map_outlined : Icons.satellite_alt_outlined, size: 18, color: MoovColors.blue),
                    const SizedBox(width: 6),
                    Text(_satellite ? 'Plan' : 'Satellite',
                        style: const TextStyle(fontWeight: FontWeight.w600, color: MoovColors.blue)),
                  ]),
                ),
              ),
            ),
          ),
          // Bouton « Ma position ».
          Positioned(
            right: 12,
            bottom: 230,
            child: SafeArea(
              top: false,
              child: FloatingActionButton.small(
                heroTag: 'me',
                tooltip: 'Ma position',
                backgroundColor: Colors.white,
                foregroundColor: MoovColors.blue,
                onPressed: _locating ? null : _goToMyLocation,
                child: _locating
                    ? const SizedBox(width: 18, height: 18, child: CircularProgressIndicator(strokeWidth: 2))
                    : Icon(_me == null ? Icons.my_location_outlined : Icons.my_location),
              ),
            ),
          ),
          // Carte du bas : adresse + confirmation.
          Positioned(
            left: 12,
            right: 12,
            bottom: 12,
            child: SafeArea(
              top: false,
              child: Material(
                elevation: 6,
                borderRadius: BorderRadius.circular(20),
                color: Colors.white,
                child: Padding(
                  padding: const EdgeInsets.all(16),
                  child: Column(mainAxisSize: MainAxisSize.min, crossAxisAlignment: CrossAxisAlignment.start, children: [
                    const Text('Lieu choisi', style: TextStyle(fontSize: 12, color: MoovColors.muted)),
                    const SizedBox(height: 4),
                    Row(children: [
                      const Icon(Icons.location_on, color: MoovColors.red, size: 20),
                      const SizedBox(width: 8),
                      Expanded(
                        child: Text(
                          _moving || _resolving
                              ? 'Recherche de l’adresse…'
                              : (_label ?? 'Point sur la carte'),
                          style: const TextStyle(fontWeight: FontWeight.w600, color: MoovColors.navy),
                          maxLines: 2,
                          overflow: TextOverflow.ellipsis,
                        ),
                      ),
                    ]),
                    const SizedBox(height: 4),
                    const Text('Déplacez la carte ou touchez-la pour placer l’épingle.',
                        style: TextStyle(fontSize: 12, color: MoovColors.muted)),
                    const SizedBox(height: 12),
                    MoovButton(
                      label: 'Confirmer ce lieu',
                      icon: Icons.check,
                      onPressed: _moving ? null : _confirm,
                    ),
                  ]),
                ),
              ),
            ),
          ),
        ],
      ),
    );
  }
}

/// Petite carte non interactive avec une ou deux épingles (détail du trajet, aperçu).
class PlacesMap extends StatelessWidget {
  const PlacesMap({super.key, required this.points, this.height = 180, this.onTap});

  /// Points à afficher : (position, couleur).
  final List<(LatLng, Color)> points;
  final double height;
  final VoidCallback? onTap;

  @override
  Widget build(BuildContext context) {
    final pts = points.map((p) => p.$1).toList();
    final options = pts.length == 1
        ? MapOptions(initialCenter: pts.first, initialZoom: 15, interactionOptions: const InteractionOptions(flags: InteractiveFlag.none), onTap: onTap == null ? null : (_, __) => onTap!())
        : MapOptions(
            initialCameraFit: CameraFit.coordinates(coordinates: pts, padding: const EdgeInsets.fromLTRB(40, 70, 40, 30)),
            interactionOptions: const InteractionOptions(flags: InteractiveFlag.none),
            onTap: onTap == null ? null : (_, __) => onTap!(),
          );
    return ClipRRect(
      borderRadius: BorderRadius.circular(16),
      child: SizedBox(
        height: height,
        child: FlutterMap(
          options: options,
          children: [
            TileLayer(
              urlTemplate: osmTiles,
              subdomains: osmSubdomains,
              fallbackUrl: osmFallbackTiles,
              userAgentPackageName: osmUserAgentPackage,
            ),
            MarkerLayer(markers: [
              for (final p in points)
                Marker(
                  point: p.$1,
                  width: 40,
                  height: 40,
                  alignment: Alignment.topCenter,
                  child: Icon(Icons.location_on, size: 40, color: p.$2,
                      shadows: const [Shadow(blurRadius: 4, color: Colors.black26)]),
                ),
            ]),
            const SimpleAttributionWidget(source: Text(mapAttribution)),
          ],
        ),
      ),
    );
  }
}
