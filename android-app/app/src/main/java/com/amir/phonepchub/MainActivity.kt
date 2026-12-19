package com.amir.phonepchub

import android.Manifest
import android.app.Activity
import android.app.AlertDialog
import android.content.pm.PackageManager
import android.database.Cursor
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.Color
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.provider.Telephony
import android.telephony.SmsManager
import android.telephony.SubscriptionManager
import android.util.Base64
import android.util.Log
import android.view.Gravity
import android.view.View
import android.view.WindowManager
import android.widget.CompoundButton
import android.widget.ImageButton
import android.widget.ImageView
import android.widget.LinearLayout
import android.widget.Switch
import android.widget.TextView
import android.widget.ViewFlipper
import androidx.core.app.ActivityCompat
import androidx.core.content.ContextCompat
import org.json.JSONArray
import org.json.JSONObject
import java.io.BufferedReader
import java.io.InputStreamReader
import java.net.Socket
import java.util.concurrent.LinkedBlockingQueue

data class PlayerInfo(
    val playerId: String,
    var title: String,
    var artist: String,
    var playing: Boolean,
    var artBitmap: Bitmap?
)

data class AudioDevice(val name: String, val description: String, val isDefault: Boolean)

class MainActivity : Activity() {

    private lateinit var statusText: TextView
    private lateinit var cpuText: TextView
    private lateinit var gpuText: TextView
    private lateinit var ramText: TextView
    private lateinit var ipText: TextView
    private lateinit var viewFlipper: ViewFlipper
    private lateinit var homeBar: LinearLayout
    private lateinit var floatingHomeButton: ImageButton

    private lateinit var playerTabsContainer: LinearLayout
    private lateinit var nowPlayingArt: ImageView
    private lateinit var nowPlayingTitle: TextView
    private lateinit var nowPlayingArtist: TextView
    private lateinit var btnPlayPause: ImageButton
    private lateinit var volumeSlider: VerticalVolumeSlider
    private lateinit var btnMute: ImageButton
    private lateinit var btnOutputDevice: ImageButton
    private lateinit var currentDeviceLabel: TextView
    private lateinit var mediaBackgroundArt: ImageView

    private lateinit var switchKeepAwake: Switch
    private lateinit var simInfoText: TextView
    private lateinit var btnSyncHistory: android.widget.Button
    private lateinit var btnSyncContacts: android.widget.Button

    private val mainHandler = Handler(Looper.getMainLooper())
    @Volatile private var running = true
    @Volatile private var currentSocket: Socket? = null
    private val outgoingQueue = LinkedBlockingQueue<String>()
    private val TAG = "PhonePCHub"

    private val players = linkedMapOf<String, PlayerInfo>()
    private var selectedPlayerId: String? = null
    private var currentVolumePercent = 50
    private var isMutedLocal = false
    private var volumeBeforeMute = 50
    private var audioDevices: List<AudioDevice> = emptyList()

    private val prefs by lazy { getSharedPreferences("phonepchub_prefs", MODE_PRIVATE) }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(R.layout.activity_main)
        hideSystemBars()

        Bridge.outgoingQueue = outgoingQueue
        requestAllPermissionsIfNeeded()

        statusText = findViewById(R.id.statusText)
        cpuText = findViewById(R.id.cpuText)
        gpuText = findViewById(R.id.gpuText)
        ramText = findViewById(R.id.ramText)
        ipText = findViewById(R.id.ipText)
        viewFlipper = findViewById(R.id.viewFlipper)
        homeBar = findViewById(R.id.homeBar)
        floatingHomeButton = findViewById(R.id.floatingHomeButton)

        playerTabsContainer = findViewById(R.id.playerTabsContainer)
        nowPlayingArt = findViewById(R.id.nowPlayingArt)
        nowPlayingTitle = findViewById(R.id.nowPlayingTitle)
        nowPlayingArtist = findViewById(R.id.nowPlayingArtist)
        btnPlayPause = findViewById(R.id.btnPlayPause)
        volumeSlider = findViewById(R.id.volumeSlider)
        btnMute = findViewById(R.id.btnMute)
        btnOutputDevice = findViewById(R.id.btnOutputDevice)
        currentDeviceLabel = findViewById(R.id.currentDeviceLabel)
        mediaBackgroundArt = findViewById(R.id.mediaBackgroundArt)

        switchKeepAwake = findViewById(R.id.switchKeepAwake)
        simInfoText = findViewById(R.id.simInfoText)
        btnSyncHistory = findViewById(R.id.btnSyncHistory)
        btnSyncContacts = findViewById(R.id.btnSyncContacts)

        findViewById<LinearLayout>(R.id.homeTileStats).setOnClickListener { showPage(1) }
        findViewById<LinearLayout>(R.id.homeTileTrackpad).setOnClickListener { showPage(2) }
        findViewById<LinearLayout>(R.id.homeTileMedia).setOnClickListener { showPage(3) }
        findViewById<LinearLayout>(R.id.homeTileSettings).setOnClickListener { showPage(4) }
        floatingHomeButton.setOnClickListener { showPage(0) }

        val keepAwakeEnabled = prefs.getBoolean("keep_awake", true)
        switchKeepAwake.isChecked = keepAwakeEnabled
        applyKeepAwake(keepAwakeEnabled)
        switchKeepAwake.setOnCheckedChangeListener { _: CompoundButton, isChecked: Boolean ->
            prefs.edit().putBoolean("keep_awake", isChecked).apply()
            applyKeepAwake(isChecked)
        }

        btnSyncHistory.setOnClickListener {
            btnSyncHistory.isEnabled = false
            btnSyncHistory.text = "Syncing..."
            Thread {
                syncSmsHistory()
                mainHandler.post {
                    btnSyncHistory.isEnabled = true
                    btnSyncHistory.text = "Sync SMS history to PC"
                }
            }.start()
        }

        btnSyncContacts.setOnClickListener {
            btnSyncContacts.isEnabled = false
            btnSyncContacts.text = "Syncing..."
            Thread {
                syncContacts()
                mainHandler.post {
                    btnSyncContacts.isEnabled = true
                    btnSyncContacts.text = "Sync contacts to PC"
                }
            }.start()
        }

        val touchpad = findViewById<TouchpadView>(R.id.touchpad)
        touchpad.onMove = { dx, dy ->
            queueCommand(JSONObject().apply { put("type", "move"); put("dx", dx); put("dy", dy) })
        }
        touchpad.onTap = {
            queueCommand(JSONObject().apply { put("type", "click"); put("button", "left") })
        }
        touchpad.onTwoFingerScroll = { dx, dy ->
            queueCommand(JSONObject().apply { put("type", "scroll"); put("dx", dx); put("dy", dy) })
        }
        touchpad.onTwoFingerTap = {
            queueCommand(JSONObject().apply { put("type", "click"); put("button", "right") })
        }
        touchpad.onDragStart = {
            queueCommand(JSONObject().apply { put("type", "mouse_down"); put("button", "left") })
        }
        touchpad.onDragMove = { dx, dy ->
            queueCommand(JSONObject().apply { put("type", "move"); put("dx", dx); put("dy", dy) })
        }
        touchpad.onDragEnd = {
            queueCommand(JSONObject().apply { put("type", "mouse_up"); put("button", "left") })
        }

        findViewById<ImageButton>(R.id.btnPrev).setOnClickListener { sendMedia("prev") }
        findViewById<ImageButton>(R.id.btnNext).setOnClickListener { sendMedia("next") }
        btnPlayPause.setOnClickListener { sendMedia("play_pause") }

        volumeSlider.onVolumeChanged = { percent ->
            currentVolumePercent = percent
            sendSetVolume(percent)
            if (percent > 0 && isMutedLocal) {
                isMutedLocal = false
                updateMuteIcon()
            }
        }

        btnMute.setOnClickListener {
            if (!isMutedLocal) {
                volumeBeforeMute = currentVolumePercent
                sendSetVolume(0)
                isMutedLocal = true
            } else {
                sendSetVolume(volumeBeforeMute)
                isMutedLocal = false
            }
            updateMuteIcon()
        }

        btnOutputDevice.setOnClickListener { showDevicePicker() }

        Thread { connectLoop() }.start()
        Thread { senderLoop() }.start()
        Thread {
            Thread.sleep(1500)
            refreshSimInfoAndSend()
        }.start()
    }

    private fun applyKeepAwake(enabled: Boolean) {
        if (enabled) {
            window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        } else {
            window.clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        }
    }

    private fun refreshSimInfoAndSend() {
        if (ContextCompat.checkSelfPermission(this, Manifest.permission.READ_PHONE_STATE) != PackageManager.PERMISSION_GRANTED) {
            return
        }
        try {
            val subMan = getSystemService(SubscriptionManager::class.java)
            val list = subMan?.activeSubscriptionInfoList ?: emptyList()
            val simsJson = JSONArray()
            val labelParts = mutableListOf<String>()
            for (info in list) {
                val obj = JSONObject()
                obj.put("subscription_id", info.subscriptionId)
                obj.put("slot_index", info.simSlotIndex)
                obj.put("display_name", info.displayName?.toString() ?: "SIM ${info.simSlotIndex + 1}")
                obj.put("carrier_name", info.carrierName?.toString() ?: "")
                simsJson.put(obj)
                labelParts.add("SIM ${info.simSlotIndex + 1}: ${info.displayName} (${info.carrierName})")
            }
            mainHandler.post {
                simInfoText.text = if (labelParts.isEmpty()) "SIM info: not available" else labelParts.joinToString("\n")
            }
            queueCommand(JSONObject().apply { put("type", "sim_info"); put("sims", simsJson) })
        } catch (e: Exception) {
            Log.e(TAG, "sim info error: ${e.message}")
        }
    }

    private fun syncContacts() {
        if (ContextCompat.checkSelfPermission(this, Manifest.permission.READ_CONTACTS) != PackageManager.PERMISSION_GRANTED) {
            return
        }
        val contacts = ContactsReader.readAll(this)
        var batch = JSONArray()
        for (c in contacts) {
            val obj = JSONObject()
            obj.put("name", c.name)
            obj.put("phone", c.phone)
            batch.put(obj)
            if (batch.length() >= 50) {
                queueCommand(JSONObject().apply { put("type", "contacts_batch"); put("contacts", batch) })
                batch = JSONArray()
            }
        }
        if (batch.length() > 0) {
            queueCommand(JSONObject().apply { put("type", "contacts_batch"); put("contacts", batch) })
        }
        Log.d(TAG, "synced ${contacts.size} contacts")
    }

    private fun syncSmsHistory() {
        if (ContextCompat.checkSelfPermission(this, Manifest.permission.READ_SMS) != PackageManager.PERMISSION_GRANTED) {
            return
        }
        val projection = arrayOf(
            Telephony.Sms.ADDRESS, Telephony.Sms.BODY, Telephony.Sms.DATE,
            Telephony.Sms.TYPE, Telephony.Sms.SUBSCRIPTION_ID
        )
        var cursor: Cursor? = null
        try {
            cursor = contentResolver.query(
                Telephony.Sms.CONTENT_URI, projection, null, null,
                Telephony.Sms.DATE + " DESC LIMIT 500"
            )
            if (cursor == null) return
            var batch = JSONArray()
            var count = 0
            while (cursor.moveToNext()) {
                val obj = JSONObject()
                obj.put("address", cursor.getString(cursor.getColumnIndexOrThrow(Telephony.Sms.ADDRESS)) ?: "")
                obj.put("body", cursor.getString(cursor.getColumnIndexOrThrow(Telephony.Sms.BODY)) ?: "")
                obj.put("date", cursor.getLong(cursor.getColumnIndexOrThrow(Telephony.Sms.DATE)))
                obj.put("msg_type", cursor.getInt(cursor.getColumnIndexOrThrow(Telephony.Sms.TYPE)))
                val subIdIdx = cursor.getColumnIndex(Telephony.Sms.SUBSCRIPTION_ID)
                obj.put("subscription_id", if (subIdIdx >= 0) cursor.getInt(subIdIdx) else JSONObject.NULL)
                batch.put(obj)
                count++
                if (batch.length() >= 50) {
                    queueCommand(JSONObject().apply { put("type", "sms_history_batch"); put("messages", batch) })
                    batch = JSONArray()
                }
            }
            if (batch.length() > 0) {
                queueCommand(JSONObject().apply { put("type", "sms_history_batch"); put("messages", batch) })
            }
            Log.d(TAG, "synced $count sms history rows")
        } catch (e: Exception) {
            Log.e(TAG, "history sync error: ${e.message}")
        } finally {
            cursor?.close()
        }
    }

    private fun showPage(index: Int) {
        viewFlipper.displayedChild = index
        homeBar.visibility = if (index == 0) View.GONE else View.VISIBLE
    }

    private fun updateMuteIcon() {
        btnMute.setBackgroundResource(
            if (isMutedLocal) R.drawable.bg_circle_button_muted else R.drawable.bg_circle_button
        )
    }

    private fun showDevicePicker() {
        if (audioDevices.isEmpty()) return
        val labels = audioDevices.map { it.description }.toTypedArray()
        val checkedIndex = audioDevices.indexOfFirst { it.isDefault }.coerceAtLeast(0)
        AlertDialog.Builder(this, android.R.style.Theme_Material_Dialog)
            .setTitle("Output device")
            .setSingleChoiceItems(labels, checkedIndex) { dialog, which ->
                val device = audioDevices[which]
                queueCommand(JSONObject().apply { put("type", "set_output_device"); put("name", device.name) })
                currentDeviceLabel.text = device.description
                dialog.dismiss()
            }
            .show()
    }

    private fun sendSetVolume(percent: Int) {
        queueCommand(JSONObject().apply { put("type", "set_volume"); put("percent", percent) })
    }

    private fun sendMedia(action: String) {
        val cmd = JSONObject().apply { put("type", "media"); put("action", action) }
        selectedPlayerId?.let { cmd.put("player", it) }
        queueCommand(cmd)
    }

    private fun requestAllPermissionsIfNeeded() {
        val needed = mutableListOf<String>()
        for (perm in listOf(
            Manifest.permission.SEND_SMS, Manifest.permission.RECEIVE_SMS,
            Manifest.permission.READ_SMS, Manifest.permission.READ_PHONE_STATE,
            Manifest.permission.READ_CONTACTS, Manifest.permission.CALL_PHONE,
            Manifest.permission.ANSWER_PHONE_CALLS
        )) {
            if (ContextCompat.checkSelfPermission(this, perm) != PackageManager.PERMISSION_GRANTED) {
                needed.add(perm)
            }
        }
        if (needed.isNotEmpty()) {
            ActivityCompat.requestPermissions(this, needed.toTypedArray(), 1001)
        }
    }

    private fun queueCommand(json: JSONObject) {
        outgoingQueue.offer(json.toString())
    }

    private fun senderLoop() {
        while (running) {
            val line = try { outgoingQueue.take() } catch (e: InterruptedException) { continue }
            val sock = currentSocket
            if (sock == null) continue
            try {
                sock.getOutputStream().write((line + "\n").toByteArray())
                sock.getOutputStream().flush()
            } catch (e: Exception) {
                Log.e(TAG, "send failed: ${e.message}")
            }
        }
    }

    private fun connectLoop() {
        while (running) {
            try {
                setStatus("Connecting...")
                val socket = Socket("127.0.0.1", 5577)
                currentSocket = socket
                setStatus("Connected")
                val reader = BufferedReader(InputStreamReader(socket.getInputStream()))
                var line: String?
                while (running) {
                    line = reader.readLine() ?: break
                    handleLine(line)
                }
                socket.close()
            } catch (e: Exception) {
                setStatus("Disconnected: ${e.message}")
            }
            currentSocket = null
            Thread.sleep(2000)
        }
    }

    private fun handleLine(line: String) {
        try {
            val json = JSONObject(line)
            when (json.optString("type", "stats")) {
                "stats" -> handleStats(json)
                "send_sms" -> handleSendSms(json)
                "now_playing_batch" -> handleNowPlayingBatch(json)
                "audio_devices" -> handleAudioDevices(json)
                "network_info" -> handleNetworkInfo(json)
                "request_sms_history" -> Thread { syncSmsHistory() }.start()
                "call" -> CallHelper.placeCall(this, json.optString("number", ""))
                "answer_call" -> CallHelper.answerCall(this)
            }
        } catch (e: Exception) {
            Log.e(TAG, "bad line: ${e.message}")
        }
    }

    private fun handleStats(json: JSONObject) {
        val cpu = json.getJSONObject("cpu")
        val gpu = json.getJSONObject("gpu")
        val ramPercent = json.getDouble("ram_percent")
        val cpuUsage = cpu.getDouble("usage_percent")
        val cpuTemp = cpu.optDouble("package_temp_c", Double.NaN)
        val cpuTempLabel = if (cpuTemp.isFinite() && cpuTemp >= 0.0) {
            "%.0f°C".format(cpuTemp)
        } else {
            "N/A"
        }
        val gpuUsage = gpu.getInt("usage_percent")
        val gpuTemp = gpu.getInt("temp_c")
        mainHandler.post {
            cpuText.text = "CPU: %.0f%%  %s".format(cpuUsage, cpuTempLabel)
            gpuText.text = "GPU: %d%%  %d°C".format(gpuUsage, gpuTemp)
            ramText.text = "RAM: %.0f%%".format(ramPercent)
        }
    }

    private fun handleNetworkInfo(json: JSONObject) {
        val localIp = json.optString("local_ip", "unknown")
        val globalIp = json.optString("global_ip", "unknown")
        mainHandler.post {
            ipText.text = "Local IP: $localIp\nGlobal IP: $globalIp"
        }
    }

    private fun handleAudioDevices(json: JSONObject) {
        val arr = json.optJSONArray("devices") ?: JSONArray()
        val list = mutableListOf<AudioDevice>()
        for (i in 0 until arr.length()) {
            val obj = arr.getJSONObject(i)
            list.add(AudioDevice(obj.optString("name"), obj.optString("description"), obj.optBoolean("is_default")))
        }
        audioDevices = list
        val current = list.firstOrNull { it.isDefault }
        if (current != null) {
            mainHandler.post { currentDeviceLabel.text = current.description }
        }
    }

    private fun friendlyPlayerName(playerId: String): String {
        val base = playerId.substringBefore(".")
        return when (base.lowercase()) {
            "brave" -> "Brave"
            "chromium" -> "Chromium"
            "firefox" -> "Firefox"
            "spotify" -> "Spotify"
            "vlc" -> "VLC"
            "mpv" -> "mpv"
            else -> base.replaceFirstChar { it.uppercase() }
        }
    }

    private fun handleNowPlayingBatch(json: JSONObject) {
        val arr = json.optJSONArray("players") ?: JSONArray()
        val volumePercent = if (json.isNull("volume_percent")) -1 else json.optInt("volume_percent", -1)
        val incomingIds = mutableSetOf<String>()

        for (i in 0 until arr.length()) {
            val obj = arr.getJSONObject(i)
            val playerId = obj.optString("player_id")
            incomingIds.add(playerId)
            val title = obj.optString("title", "")
            val artist = obj.optString("artist", "")
            val playing = obj.optBoolean("playing", false)
            val artChanged = obj.optBoolean("art_changed", false)
            val artB64 = if (obj.isNull("art_b64")) null else obj.optString("art_b64", null)

            val existing = players[playerId]
            var bitmap = existing?.artBitmap
            if (artChanged) {
                bitmap = if (artB64 != null) {
                    try {
                        val bytes = Base64.decode(artB64, Base64.DEFAULT)
                        BitmapFactory.decodeByteArray(bytes, 0, bytes.size)
                    } catch (e: Exception) { null }
                } else null
            }
            players[playerId] = PlayerInfo(playerId, title, artist, playing, bitmap)
        }

        val removed = players.keys.filter { it !in incomingIds }
        removed.forEach { players.remove(it) }

        if (selectedPlayerId == null || selectedPlayerId !in players) {
            selectedPlayerId = players.keys.firstOrNull()
        }

        mainHandler.post {
            rebuildPlayerTabs()
            renderSelectedPlayer()
            if (volumePercent in 0..100) {
                volumeSlider.setPercentExternal(volumePercent)
                if (!volumeSlider.isDragging) currentVolumePercent = volumePercent
                if (volumePercent > 0 && isMutedLocal) {
                    isMutedLocal = false
                    updateMuteIcon()
                }
            }
        }
    }

    private fun rebuildPlayerTabs() {
        playerTabsContainer.removeAllViews()
        if (players.size <= 1) return
        for ((id, _) in players) {
            val tab = TextView(this).apply {
                text = friendlyPlayerName(id)
                setTextColor(Color.WHITE)
                textSize = 13f
                setPadding(28, 14, 28, 14)
                gravity = Gravity.CENTER
                maxLines = 1
                setBackgroundResource(if (id == selectedPlayerId) R.drawable.bg_tab_selected else R.drawable.bg_tab_unselected)
                setOnClickListener {
                    selectedPlayerId = id
                    rebuildPlayerTabs()
                    renderSelectedPlayer()
                }
            }
            val params = LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.WRAP_CONTENT, LinearLayout.LayoutParams.WRAP_CONTENT
            )
            params.marginEnd = 12
            playerTabsContainer.addView(tab, params)
        }
    }

    private fun renderSelectedPlayer() {
        val info = selectedPlayerId?.let { players[it] }
        if (info == null) {
            nowPlayingTitle.text = "Nothing playing"
            nowPlayingArtist.text = ""
            nowPlayingArt.setImageResource(R.drawable.ic_music_placeholder)
            btnPlayPause.setImageResource(R.drawable.ic_play)
            mediaBackgroundArt.setImageDrawable(null)
            return
        }
        nowPlayingTitle.text = if (info.title.isBlank()) "Nothing playing" else info.title
        nowPlayingArtist.text = info.artist
        btnPlayPause.setImageResource(if (info.playing) R.drawable.ic_pause else R.drawable.ic_play)
        if (info.artBitmap != null) {
            nowPlayingArt.setImageBitmap(info.artBitmap)
            mediaBackgroundArt.setImageBitmap(info.artBitmap)
        } else {
            nowPlayingArt.setImageResource(R.drawable.ic_music_placeholder)
            mediaBackgroundArt.setImageDrawable(null)
        }
    }

    private fun handleSendSms(json: JSONObject) {
        val to = json.optString("to", "")
        val body = json.optString("body", "")
        if (to.isBlank() || body.isBlank()) return
        val subscriptionId = if (json.isNull("subscription_id")) -1 else json.optInt("subscription_id", -1)
        try {
            val smsManager = if (subscriptionId != -1) {
                SmsManager.getSmsManagerForSubscriptionId(subscriptionId)
            } else {
                SmsManager.getDefault()
            }
            val parts = smsManager.divideMessage(body)
            smsManager.sendMultipartTextMessage(to, null, parts, null, null)
            Log.d(TAG, "sent SMS to $to via sub $subscriptionId")
        } catch (e: Exception) {
            Log.e(TAG, "sms send failed: ${e.message}")
        }
    }

    private fun setStatus(text: String) { mainHandler.post { statusText.text = text } }

    override fun onWindowFocusChanged(hasFocus: Boolean) {
        super.onWindowFocusChanged(hasFocus)
        if (hasFocus) hideSystemBars()
    }

    private fun hideSystemBars() {
        @Suppress("DEPRECATION")
        window.decorView.systemUiVisibility = (
            View.SYSTEM_UI_FLAG_LAYOUT_STABLE
            or View.SYSTEM_UI_FLAG_LAYOUT_HIDE_NAVIGATION
            or View.SYSTEM_UI_FLAG_LAYOUT_FULLSCREEN
            or View.SYSTEM_UI_FLAG_HIDE_NAVIGATION
            or View.SYSTEM_UI_FLAG_FULLSCREEN
            or View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY
        )
    }

    override fun onDestroy() {
        running = false
        super.onDestroy()
    }
}
