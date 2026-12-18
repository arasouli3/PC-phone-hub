package com.amir.phonepchub

import android.content.Context
import android.provider.ContactsContract

object ContactsReader {
    data class Contact(val name: String, val phone: String)

    fun readAll(context: Context): List<Contact> {
        val results = mutableListOf<Contact>()
        val cursor = context.contentResolver.query(
            ContactsContract.CommonDataKinds.Phone.CONTENT_URI,
            arrayOf(
                ContactsContract.CommonDataKinds.Phone.DISPLAY_NAME,
                ContactsContract.CommonDataKinds.Phone.NUMBER
            ),
            null, null, null
        ) ?: return results

        cursor.use {
            val nameIdx = it.getColumnIndex(ContactsContract.CommonDataKinds.Phone.DISPLAY_NAME)
            val numberIdx = it.getColumnIndex(ContactsContract.CommonDataKinds.Phone.NUMBER)
            while (it.moveToNext()) {
                val name = if (nameIdx >= 0) it.getString(nameIdx) ?: "" else ""
                val number = if (numberIdx >= 0) it.getString(numberIdx) ?: "" else ""
                if (number.isNotBlank()) results.add(Contact(name, number))
            }
        }
        return results
    }
}
