import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter_map/flutter_map.dart';
import 'package:geolocator/geolocator.dart';
import 'package:latlong2/latlong.dart';
import 'package:url_launcher/url_launcher.dart';

import '../../api/moov_api.dart';
import '../../models/models.dart';
import '../../theme.dart';
import '../../utils/format.dart';
import '../../utils/geo.dart';
import '../../widgets/common.dart';

/// Pendant le trajet : carte de l'itinéraire, position actuelle en direct et bouton SOS.
class LiveTripScreen extends StatefulWidget {
  const LiveTripScreen({super.key, required this.trip, this.driverContact});

  final Trip trip;

  /// Coordonnées du conducteur (pour le passager), partagées dans le message d'urgence.
  final Contact? driverContact;

  @override
  State<LiveTripScreen> createState() => _LiveTripScreenState();
}

class _LiveTripScreenState extends State<LiveTripScreen> {
  final _map = MapController();
  LatLng? _from;
  LatLng? _to;
  RoadRoute? _route;
  LatLng? _me;
  String? _gpsError;
  bool _follow = true;
  bool _alertSent = false;
  StreamSubscription<Position>? _sub;

  Trip get t => widget.trip;

  @override
  void initState() {
    super.initState();
    _loadRoute();
    _startGps();
  }

  @override
  void dispose() {
    _sub?.cancel();
    super.dispose();
  }

  /// Départ et arrivée : points placés par le conducteur, sinon le centre des villes.
  Future<void> _loadRoute() async {
    final from = t.departurePoint ?? await _city(t.departureCity);
    final to = t.arrivalPoint ?? await _city(t.arrivalCity);
    if (!mounted) return;
    setState(() {
      _from = from;
      _to = to;
    });
    if (from != null && to != null) {
      final route = await RoadRoute.between(from, to);
      if (mounted) setState(() => _route = route);
      if (_me == null) _fitAll();
    }
  }

  Future<LatLng?> _city(String name) async {
    final results = await Geocoder.search('$name, Maroc', limit: 1);
    return results.isEmpty ? null : results.first.point;
  }

  Future<void> _startGps() async {
    final first = await MyLocation.get();
    if (!mounted) return;
    setState(() {
      _me = first.point;
      _gpsError = first.error;
    });
    if (first.point == null) return;
    _center(first.point!);
    _sub = Geolocator.getPositionStream(
      locationSettings: const LocationSettings(accuracy: LocationAccuracy.high, distanceFilter: 10),
    ).listen((p) {
      if (!mounted) return;
      final point = LatLng(p.latitude, p.longitude);
      setState(() => _me = point);
      if (_follow) _center(point);
    }, onError: (_) {});
  }

  void _center(LatLng p) {
    try {
      _map.move(p, _map.camera.zoom < 13 ? 15 : _map.camera.zoom);
    } catch (_) {
      // La carte n'est pas encore affichée : elle se centrera à la prochaine position.
    }
  }

  void _fitAll() {
    final pts = <LatLng>[
      if (_from != null) _from!,
      if (_to != null) _to!,
      if (_me != null) _me!,
      ...?_route?.points,
    ];
    if (pts.length < 2) return;
    setState(() => _follow = false);
    try {
      // Marges : bouton SOS en haut, panneau d'informations en bas.
      _map.fitCamera(
          CameraFit.coordinates(coordinates: pts, padding: const EdgeInsets.fromLTRB(40, 90, 70, 290)));
    } catch (_) {}
  }

  String get _status {
    final now = DateTime.now();
    if (t.isCompleted) return 'Trajet terminé';
    if (t.status == 'cancelled') return 'Trajet annulé';
    if (now.isBefore(t.departureTime)) {
      return 'Départ ${isSameDay(now, t.departureTime) ? "aujourd'hui" : formatDayShort(t.departureTime)} '
          'à ${formatTime(t.departureTime)}';
    }
    final end = t.arrivalTime;
    if (end != null && now.isAfter(end)) return 'Arrivée prévue à ${formatTime(end)} (dépassée)';
    return end == null ? 'Trajet en cours' : 'En route · arrivée prévue à ${formatTime(end)}';
  }

  String? get _remaining {
    if (_me == null || _to == null) return null;
    final km = const Distance().as(LengthUnit.Meter, _me!, _to!) / 1000;
    return km < 1 ? 'Moins d’1 km de l’arrivée' : '≈ ${km.toStringAsFixed(km < 10 ? 1 : 0)} km de l’arrivée (à vol d’oiseau)';
  }

  // ---------------------------------------------------------------- SOS

  String get _mapsLink => _me == null ? '' : 'https://maps.google.com/?q=${_me!.latitude},${_me!.longitude}';

  String get _helpMessage {
    final car = t.vehicle == null
        ? ''
        : ', ${t.vehicle!.label}${t.vehicle!.plateNumber.isNotEmpty ? ' (${t.vehicle!.plateNumber})' : ''}';
    final driverPhone = widget.driverContact?.phone ?? '';
    return "🚨 J'ai besoin d'aide. Je suis en covoiturage MOOV ${t.departureCity} → ${t.arrivalCity} "
        'avec ${t.driver.fullName}$car${driverPhone.isNotEmpty ? ', tél. $driverPhone' : ''}. '
        '${_me == null ? 'Ma position GPS est indisponible.' : 'Ma position : $_mapsLink'}';
  }

  /// Prévient l'équipe MOOV (une fois par ouverture de l'écran, sauf demande explicite).
  Future<void> _alertMoov(String action, {bool force = false}) async {
    if (_alertSent && !force) return;
    _alertSent = true;
    try {
      final (sent, detail) = await MoovApi.sendSos(t.id, lat: _me?.latitude, lng: _me?.longitude, action: action);
      if (!sent) _alertSent = false;
      if (mounted && (force || !sent)) showSnack(context, detail, error: !sent);
    } catch (e) {
      _alertSent = false;
      if (mounted && force) showSnack(context, "Alerte non envoyée : $e. Appelle directement le 19.", error: true);
    }
  }

  Future<void> _call(String number, String action) async {
    _alertMoov(action);
    await launchUrl(Uri(scheme: 'tel', path: number));
  }

  Future<void> _sharePosition(bool whatsapp) async {
    _alertMoov(whatsapp ? 'whatsapp' : 'sms');
    final text = _helpMessage;
    final uri = whatsapp
        ? Uri.parse('https://wa.me/?text=${Uri.encodeComponent(text)}')
        : Uri(scheme: 'sms', path: '', queryParameters: {'body': text});
    if (!await launchUrl(uri, mode: LaunchMode.externalApplication) && mounted) {
      showSnack(context, 'Impossible d’ouvrir l’application de messages.', error: true);
    }
  }

  void _openSos() {
    showModalBottomSheet<void>(
      context: context,
      showDragHandle: true,
      isScrollControlled: true,
      builder: (ctx) {
        Widget tile(IconData icon, String title, String subtitle, VoidCallback onTap, {Color color = MoovColors.red}) =>
            ListTile(
              leading: CircleAvatar(backgroundColor: color.withValues(alpha: 0.12), child: Icon(icon, color: color)),
              title: Text(title, style: const TextStyle(fontWeight: FontWeight.w700)),
              subtitle: Text(subtitle),
              onTap: () {
                Navigator.pop(ctx);
                onTap();
              },
            );
        return SafeArea(
          child: SingleChildScrollView(
            padding: const EdgeInsets.fromLTRB(8, 0, 8, 16),
            child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
              const Padding(
                padding: EdgeInsets.fromLTRB(16, 0, 16, 4),
                child: Text('Urgence', style: TextStyle(fontSize: 22, fontWeight: FontWeight.w800, color: MoovColors.red)),
              ),
              const Padding(
                padding: EdgeInsets.fromLTRB(16, 0, 16, 8),
                child: Text("Choisis une action. L'équipe MOOV est prévenue automatiquement avec ta position.",
                    style: TextStyle(color: MoovColors.muted)),
              ),
              tile(Icons.local_police_outlined, 'Appeler la police · 19', 'En ville', () => _call('19', 'police')),
              tile(Icons.shield_outlined, 'Appeler la gendarmerie · 177', 'Sur la route, hors des villes',
                  () => _call('177', 'gendarmerie')),
              tile(Icons.local_hospital_outlined, 'Appeler les secours · 15', 'Ambulance, pompiers, accident',
                  () => _call('15', 'secours')),
              const Divider(),
              tile(Icons.sms_outlined, 'Envoyer ma position par SMS', 'À un proche, avec le trajet et la voiture',
                  () => _sharePosition(false), color: MoovColors.blue),
              tile(Icons.chat_outlined, 'Envoyer ma position par WhatsApp', 'À un proche, avec le trajet et la voiture',
                  () => _sharePosition(true), color: MoovColors.green),
              tile(Icons.support_agent, "Prévenir l'équipe MOOV", 'Elle reçoit ta position et te rappelle',
                  () => _alertMoov('equipe', force: true), color: MoovColors.blue),
            ]),
          ),
        );
      },
    );
  }

  // ---------------------------------------------------------------- Écran

  @override
  Widget build(BuildContext context) {
    final center = _me ?? _from ?? defaultCenter;
    return Scaffold(
      appBar: AppBar(title: Text(t.route)),
      body: Stack(children: [
        FlutterMap(
          mapController: _map,
          options: MapOptions(
            initialCenter: center,
            initialZoom: 13,
            onPositionChanged: (_, hasGesture) {
              if (hasGesture && _follow) setState(() => _follow = false);
            },
          ),
          children: [
            TileLayer(
              urlTemplate: osmTiles,
              subdomains: osmSubdomains,
              fallbackUrl: osmFallbackTiles,
              userAgentPackageName: osmUserAgentPackage,
            ),
            if (_route != null)
              PolylineLayer(polylines: [
                Polyline(points: _route!.points, strokeWidth: 5, color: MoovColors.blue.withValues(alpha: 0.8)),
              ])
            else if (_from != null && _to != null)
              PolylineLayer(polylines: [
                Polyline(points: [_from!, _to!], strokeWidth: 3, color: MoovColors.blue.withValues(alpha: 0.5)),
              ]),
            MarkerLayer(markers: [
              if (_from != null)
                Marker(
                  point: _from!,
                  width: 36,
                  height: 36,
                  child: const Icon(Icons.radio_button_checked, color: MoovColors.green, size: 28),
                ),
              if (_to != null)
                Marker(
                  point: _to!,
                  width: 40,
                  height: 40,
                  alignment: Alignment.topCenter,
                  child: const Icon(Icons.location_on, color: MoovColors.red, size: 40),
                ),
              if (_me != null)
                Marker(
                  point: _me!,
                  width: 26,
                  height: 26,
                  child: Container(
                    decoration: BoxDecoration(
                      color: MoovColors.blue,
                      shape: BoxShape.circle,
                      border: Border.all(color: Colors.white, width: 4),
                      boxShadow: const [BoxShadow(blurRadius: 8, color: Colors.black38)],
                    ),
                  ),
                ),
            ]),
            const SimpleAttributionWidget(source: Text(mapAttribution)),
          ],
        ),
        // Boutons carte
        Positioned(
          right: 12,
          top: 12,
          child: Column(children: [
            FloatingActionButton.small(
              heroTag: 'me',
              tooltip: 'Ma position',
              backgroundColor: Colors.white,
              onPressed: _me == null
                  ? _startGps
                  : () {
                      setState(() => _follow = true);
                      _center(_me!);
                    },
              child: Icon(_follow ? Icons.my_location : Icons.location_searching, color: MoovColors.blue),
            ),
            const SizedBox(height: 8),
            FloatingActionButton.small(
              heroTag: 'all',
              tooltip: 'Tout le trajet',
              backgroundColor: Colors.white,
              onPressed: _fitAll,
              child: const Icon(Icons.route, color: MoovColors.blue),
            ),
          ]),
        ),
        // Bouton SOS
        Positioned(
          left: 16,
          top: 12,
          child: FloatingActionButton.extended(
            heroTag: 'sos',
            backgroundColor: MoovColors.red,
            foregroundColor: Colors.white,
            onPressed: _openSos,
            icon: const Icon(Icons.warning_amber_rounded),
            label: const Text('SOS', style: TextStyle(fontWeight: FontWeight.w800, letterSpacing: 1)),
          ),
        ),
        // Panneau d'informations
        Positioned(
          left: 12,
          right: 12,
          bottom: 16,
          child: MoovCard(
            child: Column(crossAxisAlignment: CrossAxisAlignment.start, mainAxisSize: MainAxisSize.min, children: [
              Text(_status, style: const TextStyle(fontWeight: FontWeight.w800, fontSize: 17)),
              const SizedBox(height: 4),
              Text(formatTripWhen(t.departureTime, t.arrivalTime), style: Theme.of(context).textTheme.bodySmall),
              if (_route != null)
                Text(
                  'Itinéraire : ${(_route!.meters / 1000).toStringAsFixed(0)} km · '
                  '${formatDuration(DateTime(0), DateTime(0).add(Duration(seconds: _route!.seconds.round())))}',
                  style: Theme.of(context).textTheme.bodySmall,
                ),
              if (_remaining != null) ...[
                const SizedBox(height: 4),
                Text(_remaining!, style: const TextStyle(color: MoovColors.blue, fontWeight: FontWeight.w600)),
              ],
              if (_gpsError != null) ...[
                const SizedBox(height: 6),
                Text(_gpsError!, style: const TextStyle(color: MoovColors.red)),
              ],
              const SizedBox(height: 8),
              Row(children: [
                UserAvatar(t.driver, size: 30),
                const SizedBox(width: 8),
                Expanded(
                  child: Text(
                    '${t.driver.fullName}${t.vehicle == null ? '' : ' · ${t.vehicle!.label}'}',
                    maxLines: 1,
                    overflow: TextOverflow.ellipsis,
                  ),
                ),
              ]),
            ]),
          ),
        ),
      ]),
    );
  }
}
