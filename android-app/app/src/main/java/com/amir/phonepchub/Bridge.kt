package com.amir.phonepchub

import java.util.concurrent.LinkedBlockingQueue

object Bridge {
    var outgoingQueue: LinkedBlockingQueue<String>? = null

    fun send(json: String) {
        outgoingQueue?.offer(json)
    }
}
