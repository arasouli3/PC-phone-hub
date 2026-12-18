package com.amir.phonepchub

import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.provider.Telephony
import org.json.JSONObject

class SmsReceiver : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent) {
        val subscriptionId = intent.getIntExtra("subscription", -1)
        val messages = Telephony.Sms.Intents.getMessagesFromIntent(intent)
        for (msg in messages) {
            val from = msg.originatingAddress ?: "unknown"
            val body = msg.messageBody ?: ""
            val json = JSONObject().apply {
                put("type", "sms_in")
                put("from", from)
                put("body", body)
                put("ts", System.currentTimeMillis())
                if (subscriptionId != -1) put("subscription_id", subscriptionId) else put("subscription_id", JSONObject.NULL)
            }
            Bridge.send(json.toString())
        }
    }
}
