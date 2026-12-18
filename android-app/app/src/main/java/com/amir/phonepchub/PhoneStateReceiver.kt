package com.amir.phonepchub

import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.telephony.TelephonyManager
import org.json.JSONObject

class PhoneStateReceiver : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent) {
        val state = intent.getStringExtra(TelephonyManager.EXTRA_STATE) ?: return
        val incomingNumber = intent.getStringExtra(TelephonyManager.EXTRA_INCOMING_NUMBER) ?: ""

        if (state == TelephonyManager.EXTRA_STATE_RINGING) {
            val json = JSONObject().apply {
                put("type", "incoming_call")
                put("number", incomingNumber)
            }
            Bridge.send(json.toString())
        }
    }
}
