package ma.moov.moov

import android.app.NotificationChannel
import android.app.NotificationManager
import android.os.Build
import android.os.Bundle
import io.flutter.embedding.android.FlutterActivity

class MainActivity : FlutterActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        // Canal « MOOV » en priorité haute : les notifications s'affichent en bandeau, avec le son.
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            val channel = NotificationChannel("moov", "MOOV", NotificationManager.IMPORTANCE_HIGH).apply {
                description = "Réservations, acceptations, annulations et avis"
            }
            getSystemService(NotificationManager::class.java).createNotificationChannel(channel)
        }
    }
}
