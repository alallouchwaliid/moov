import 'package:firebase_core/firebase_core.dart';

/// Configuration Firebase de l'app Android (projet « moov », moov-c8d73).
/// Ces valeurs identifient le projet et sont intégrées à toute app Android : elles ne sont pas secrètes.
/// La clé secrète d'envoi (compte de service) reste sur le serveur, dans FIREBASE_SERVICE_ACCOUNT.
const firebaseConfigured = true;

const firebaseOptions = FirebaseOptions(
  apiKey: 'AIzaSyBw99MgnI0ldon6JcJlK7v8bZhn8uZDY0c',
  appId: '1:307170285635:android:eb567c40b4a27f277d1cf6',
  messagingSenderId: '307170285635',
  projectId: 'moov-c8d73',
  storageBucket: 'moov-c8d73.firebasestorage.app',
);
