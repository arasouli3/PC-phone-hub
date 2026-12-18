package com.amir.phonepchub

import android.Manifest
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.net.Uri
import android.telecom.TelecomManager
import androidx.core.content.ContextCompat

object CallHelper {
    fun placeCall(context: Context, number: String) {
        if (ContextCompat.checkSelfPermission(context, Manifest.permission.CALL_PHONE)
            != PackageManager.PERMISSION_GRANTED
        ) return
        val intent = Intent(Intent.ACTION_CALL, Uri.parse("tel:$number"))
        intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
        context.startActivity(intent)
    }

    fun answerCall(context: Context) {
        if (ContextCompat.checkSelfPermission(context, Manifest.permission.ANSWER_PHONE_CALLS)
            != PackageManager.PERMISSION_GRANTED
        ) return
        val telecomManager = context.getSystemService(Context.TELECOM_SERVICE) as? TelecomManager
        try {
            telecomManager?.acceptRingingCall()
        } catch (e: SecurityException) {
            // Permission denied at the OS level despite the check above; ignore.
        }
    }
}
