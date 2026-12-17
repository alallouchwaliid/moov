import 'dart:async';

import 'package:firebase_core/firebase_core.dart';
import 'package:firebase_messaging/firebase_messaging.dart';
import 'package:flutter/foundation.dart';
import 'package:flutter/material.dart';

import '../api/moov_api.dart';
import '../firebase_options.dart';
import '../screens/notifications_screen.dart';
import '../theme.dart';

/// Clés globales : ouvrir une page ou afficher un bandeau depuis une notification push.
final navigatorKey = GlobalKey<NavigatorState>();
final messengerKey = GlobalKey<ScaffoldMessengerState>();

/// Notifications push (Firebase Cloud Messaging) : réservation, acceptation, annulation, avis…
///
/// - App fermée ou en arrière-plan : Android affiche la notification ; la toucher ouvre la bonne page.
/// - App ouverte : un bandeau s'affiche en bas de l'écran, avec un bouton « Voir ».
/// Désactivé sur le web et tant que Firebase n'est pas configuré (firebase_options.dart).
class PushService {
  PushService._();

  static bool _started = false;
  static String? _token;
  static StreamSubscription<String>? _refreshSub;

  static bool get _supported => !kIsWeb && defaultTargetPlatform == TargetPlatform.android && firebaseConfigured;

  /// Au lancement de l'app : prépare Firebase et les réactions aux notifications.
  static Future<void> init() async {
    if (!_supported || _started) return;
    try {
      await Firebase.initializeApp(options: firebaseOptions);
      FirebaseMessaging.onMessage.listen(_showInApp);
      FirebaseMessaging.onMessageOpenedApp.listen(_open);
      final initial = await FirebaseMessaging.instance.getInitialMessage();
      if (initial != null) {
        // L'app a été lancée en touchant la notification : on ouvre la page une fois l'écran prêt.
        Future.delayed(const Duration(seconds: 2), () => _open(initial));
      }
      _started = true;
    } catch (e) {
      debugPrint('Push indisponible : $e');
    }
  }

  /// Après la connexion : demande l'autorisation et enregistre ce téléphone sur le serveur.
  static Future<void> registerForUser() async {
    if (!_started) return;
    try {
      final messaging = FirebaseMessaging.instance;
      await messaging.requestPermission();
      _token = await messaging.getToken();
      if (_token != null) await MoovApi.registerDevice(_token!, 'android');
      _refreshSub ??= messaging.onTokenRefresh.listen((t) {
        _token = t;
        MoovApi.registerDevice(t, 'android').catchError((_) {});
      });
    } catch (e) {
      debugPrint('Enregistrement push impossible : $e');
    }
  }

  /// Avant la déconnexion : ce téléphone ne reçoit plus les notifications de ce compte.
  static Future<void> unregister() async {
    final token = _token;
    if (!_started || token == null) return;
    try {
      await MoovApi.removeDevice(token);
    } catch (_) {
      // Hors ligne : le serveur oubliera le jeton quand un autre compte se connectera sur ce téléphone.
    }
  }

  static Widget? _target(RemoteMessage m) => notificationTarget(
        m.data['kind'] as String? ?? '',
        tripId: int.tryParse(m.data['trip_id'] as String? ?? ''),
        bookingId: int.tryParse(m.data['booking_id'] as String? ?? ''),
      );

  static void _open(RemoteMessage m) {
    final target = _target(m);
    final id = int.tryParse(m.data['notification_id'] as String? ?? '');
    if (id != null) MoovApi.markRead(id).catchError((_) {});
    if (target != null) navigatorKey.currentState?.push(MaterialPageRoute(builder: (_) => target));
  }

  static void _showInApp(RemoteMessage m) {
    final n = m.notification;
    if (n == null) return;
    final target = _target(m);
    messengerKey.currentState?.showSnackBar(SnackBar(
      backgroundColor: MoovColors.blue,
      behavior: SnackBarBehavior.floating,
      duration: const Duration(seconds: 6),
      content: Column(mainAxisSize: MainAxisSize.min, crossAxisAlignment: CrossAxisAlignment.start, children: [
        Text(n.title ?? 'MOOV', style: const TextStyle(fontWeight: FontWeight.w700, color: Colors.white)),
        if ((n.body ?? '').isNotEmpty) Text(n.body!, style: const TextStyle(color: Colors.white)),
      ]),
      action: target == null
          ? null
          : SnackBarAction(label: 'Voir', textColor: Colors.white, onPressed: () => _open(m)),
    ));
  }
}
