package ir.mrsiavash.elagent

import android.app.Notification
import android.service.notification.NotificationListenerService
import android.service.notification.StatusBarNotification

data class LocalNotificationPreview(
    val key: String,
    val appLabel: String,
    val title: String,
    val text: String,
    val postedAt: Long
)

/**
 * Reads active notification previews only when the owner explicitly requests them.
 * Notification text is never collected from passive notification callbacks, persisted,
 * logged, or forwarded to an AI provider / Hub.
 */
class ELAgentNotificationListenerService : NotificationListenerService() {
    override fun onListenerConnected() {
        super.onListenerConnected()
        LocalNotificationRuntime.attach(this)
    }

    override fun onListenerDisconnected() {
        LocalNotificationRuntime.detach(this)
        super.onListenerDisconnected()
    }

    internal fun snapshotActiveNotifications(): List<LocalNotificationPreview> {
        val active = runCatching { getActiveNotifications()?.asList().orEmpty() }
            .getOrElse { return emptyList() }

        return active.asSequence()
            .filter { it.packageName != packageName }
            .mapNotNull(::toPreview)
            .sortedByDescending { it.postedAt }
            .take(MAX_ITEMS)
            .toList()
    }

    private fun toPreview(sbn: StatusBarNotification): LocalNotificationPreview? {
        val extras = sbn.notification?.extras ?: return null
        val title = extras.getCharSequence(Notification.EXTRA_TITLE)?.toString()?.take(120).orEmpty()
        val text = (
            extras.getCharSequence(Notification.EXTRA_BIG_TEXT)
                ?: extras.getCharSequence(Notification.EXTRA_TEXT)
        )?.toString()?.take(420).orEmpty()
        if (title.isBlank() && text.isBlank()) return null

        val label = runCatching {
            val info = packageManager.getApplicationInfo(sbn.packageName, 0)
            packageManager.getApplicationLabel(info).toString().take(80)
        }.getOrDefault(sbn.packageName)

        return LocalNotificationPreview(
            key = sbn.key,
            appLabel = label,
            title = title.ifBlank { "اعلان" },
            text = text,
            postedAt = sbn.postTime
        )
    }

    companion object {
        private const val MAX_ITEMS = 30
    }
}

object LocalNotificationRuntime {
    @Volatile private var activeService: ELAgentNotificationListenerService? = null

    internal fun attach(service: ELAgentNotificationListenerService) {
        activeService = service
    }

    internal fun detach(service: ELAgentNotificationListenerService) {
        if (activeService === service) activeService = null
    }

    /**
     * Returns null when Android has not connected the granted listener yet.
     * The snapshot is created only for an explicit owner request.
     */
    fun snapshot(): List<LocalNotificationPreview>? {
        val service = activeService ?: return null
        return runCatching { service.snapshotActiveNotifications() }.getOrNull()
    }
}
