package com.amir.phonepchub

import android.content.Context
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.graphics.RectF
import android.util.AttributeSet
import android.view.MotionEvent
import android.view.View

class VerticalVolumeSlider(context: Context, attrs: AttributeSet?) : View(context, attrs) {

    var onVolumeChanged: ((Int) -> Unit)? = null
    var isDragging = false
        private set

    private var percent = 50f

    private val trackPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        color = Color.parseColor("#3A3A3A")
    }
    private val fillPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        color = Color.parseColor("#8B5CF6")
    }
    private val thumbPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        color = Color.WHITE
    }

    fun setPercentExternal(p: Int) {
        if (!isDragging) {
            percent = p.coerceIn(0, 100).toFloat()
            invalidate()
        }
    }

    override fun onDraw(canvas: Canvas) {
        super.onDraw(canvas)
        val w = width.toFloat()
        val h = height.toFloat()
        val trackWidth = w * 0.4f
        val left = (w - trackWidth) / 2f
        val right = left + trackWidth
        val radius = trackWidth / 2f

        canvas.drawRoundRect(RectF(left, 0f, right, h), radius, radius, trackPaint)

        val fillTop = h * (1f - percent / 100f)
        canvas.drawRoundRect(RectF(left, fillTop, right, h), radius, radius, fillPaint)

        val thumbRadius = trackWidth * 0.85f
        val thumbY = fillTop.coerceIn(thumbRadius, h - thumbRadius)
        canvas.drawCircle(w / 2f, thumbY, thumbRadius, thumbPaint)
    }

    override fun onTouchEvent(event: MotionEvent): Boolean {
        when (event.action) {
            MotionEvent.ACTION_DOWN, MotionEvent.ACTION_MOVE -> {
                isDragging = true
                val h = height.toFloat()
                if (h > 0) {
                    val newPercent = (1f - (event.y / h)) * 100f
                    percent = newPercent.coerceIn(0f, 100f)
                    invalidate()
                    onVolumeChanged?.invoke(percent.toInt())
                }
            }
            MotionEvent.ACTION_UP, MotionEvent.ACTION_CANCEL -> isDragging = false
        }
        return true
    }
}
