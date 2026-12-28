package ir.mrsiavash.elagent

import java.io.File
import org.junit.Assert.assertTrue
import org.junit.Test

class MainActivityCallConfirmationSourceTest {
    @Test
    fun voiceInitiatedCallsRequireRecipientDialogBeforeCapabilityGrant() {
        val source = File("src/main/java/ir/mrsiavash/elagent/MainActivity.kt").readText()
        val start = source.indexOf("private fun placeFatherCallFromExplicitCommand()")
        assertTrue("voice call handler must exist", start >= 0)
        val end = source.indexOf("private fun placeFatherCall()", start)
        assertTrue("manual call handler must follow voice handler", end > start)
        val handler = source.substring(start, end)

        val positiveConfirmation = handler.indexOf(".setPositiveButton(\"تماس\")")
        val negativeConfirmation = handler.indexOf(".setNegativeButton(\"انصراف\")")
        val capabilityGrant = handler.indexOf("confirmedActionIds = setOf(actionId)")

        assertTrue("voice call must show an explicit positive confirmation", positiveConfirmation >= 0)
        assertTrue("voice call must offer cancellation", negativeConfirmation >= 0)
        assertTrue("capability grant must occur only inside the positive confirmation callback",
            capabilityGrant > positiveConfirmation)
    }
}
