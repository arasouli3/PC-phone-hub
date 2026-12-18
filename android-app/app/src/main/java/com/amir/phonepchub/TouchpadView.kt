package com.amir.phonepchub

import android.content.Context
import android.graphics.Color
import android.util.AttributeSet
import android.view.MotionEvent
import android.view.View
import kotlin.math.abs
import kotlin.math.hypot

class TouchpadView(context: Context, attrs: AttributeSet?) : View(context, attrs) {

    var onMove: ((Int, Int) -> Unit)? = null
    var onTap: (() -> Unit)? = null
    var onTwoFingerTap: (() -> Unit)? = null
    var onTwoFingerScroll: ((Int, Int) -> Unit)? = null
    var onDragStart: (() -> Unit)? = null
    var onDragMove: ((Int, Int) -> Unit)? = null
    var onDragEnd: (() -> Unit)? = null

    private var primaryPointerId = -1
    private var lastX = 0f
    private var lastY = 0f
    private var downX = 0f
    private var downY = 0f
    private var downTime = 0L
    private var moved = false

    private var twoFingerMode = false
    private var twoFingerGestureKind = GestureKind.UNDECIDED
    private var ignoreRestOfGesture = false
    private var twoFingerDownTime = 0L

    private var p0StartX = 0f
    private var p0StartY = 0f
    private var p1StartX = 0f
    private var p1StartY = 0f
    private var lastScrollX = 0f
    private var lastScrollY = 0f
    private var dragMovingPointerId = -1
    private var dragLastX = 0f
    private var dragLastY = 0f

    private val moveThreshold = 14f
    private val stationaryThreshold = 10f
    private val tapMaxDurationMs = 300L

    private enum class GestureKind { UNDECIDED, SCROLL, DRAG, TAP_CANDIDATE }

    init {
        setBackgroundColor(Color.parseColor("#222222"))
    }

    override fun onTouchEvent(event: MotionEvent): Boolean {
        when (event.actionMasked) {
            MotionEvent.ACTION_DOWN -> {
                primaryPointerId = event.getPointerId(0)
                lastX = event.getX(0)
                lastY = event.getY(0)
                downX = lastX
                downY = lastY
                downTime = System.currentTimeMillis()
                moved = false
                twoFingerMode = false
                twoFingerGestureKind = GestureKind.UNDECIDED
                ignoreRestOfGesture = false
            }
            MotionEvent.ACTION_POINTER_DOWN -> {
                if (event.pointerCount == 2 && !ignoreRestOfGesture) {
                    twoFingerMode = true
                    twoFingerGestureKind = GestureKind.UNDECIDED
                    twoFingerDownTime = System.currentTimeMillis()
                    p0StartX = event.getX(0); p0StartY = event.getY(0)
                    p1StartX = event.getX(1); p1StartY = event.getY(1)
                    lastScrollX = (event.getX(0) + event.getX(1)) / 2f
                    lastScrollY = (event.getY(0) + event.getY(1)) / 2f
                }
            }
            MotionEvent.ACTION_MOVE -> {
                if (ignoreRestOfGesture) return true
                if (twoFingerMode && event.pointerCount >= 2) {
                    handleTwoFingerMove(event)
                } else {
                    val idx = event.findPointerIndex(primaryPointerId)
                    if (idx >= 0) {
                        val x = event.getX(idx)
                        val y = event.getY(idx)
                        val dx = (x - lastX).toInt()
                        val dy = (y - lastY).toInt()
                        if (abs(x - downX) > moveThreshold || abs(y - downY) > moveThreshold) moved = true
                        if (dx != 0 || dy != 0) onMove?.invoke(dx, dy)
                        lastX = x
                        lastY = y
                    }
                }
            }
            MotionEvent.ACTION_POINTER_UP -> {
                if (event.pointerCount == 2 && twoFingerMode && !ignoreRestOfGesture) {
                    when (twoFingerGestureKind) {
                        GestureKind.DRAG -> {
                            onDragEnd?.invoke()
                            ignoreRestOfGesture = true
                        }
                        GestureKind.UNDECIDED, GestureKind.TAP_CANDIDATE -> {
                            val elapsed = System.currentTimeMillis() - twoFingerDownTime
                            if (elapsed < tapMaxDurationMs) {
                                onTwoFingerTap?.invoke()
                                ignoreRestOfGesture = true
                            }
                        }
                        GestureKind.SCROLL -> { /* nothing extra on release */ }
                    }
                    twoFingerMode = false
                }
                val remainingIndex = if (event.actionIndex == 0) 1 else 0
                if (remainingIndex < event.pointerCount) {
                    primaryPointerId = event.getPointerId(remainingIndex)
                    lastX = event.getX(remainingIndex)
                    lastY = event.getY(remainingIndex)
                }
            }
            MotionEvent.ACTION_UP -> {
                if (!ignoreRestOfGesture && !twoFingerMode && !moved) {
                    val elapsed = System.currentTimeMillis() - downTime
                    if (elapsed < tapMaxDurationMs) onTap?.invoke()
                }
                twoFingerMode = false
                ignoreRestOfGesture = false
            }
            MotionEvent.ACTION_CANCEL -> {
                if (twoFingerGestureKind == GestureKind.DRAG) onDragEnd?.invoke()
                twoFingerMode = false
                ignoreRestOfGesture = false
            }
        }
        return true
    }

    private fun handleTwoFingerMove(event: MotionEvent) {
        val x0 = event.getX(0); val y0 = event.getY(0)
        val x1 = event.getX(1); val y1 = event.getY(1)

        when (twoFingerGestureKind) {
            GestureKind.UNDECIDED -> {
                val move0 = hypot((x0 - p0StartX).toDouble(), (y0 - p0StartY).toDouble()).toFloat()
                val move1 = hypot((x1 - p1StartX).toDouble(), (y1 - p1StartY).toDouble()).toFloat()

                val p0Stationary = move0 < stationaryThreshold
                val p1Stationary = move1 < stationaryThreshold

                if (!p0Stationary && !p1Stationary) {
                    // Both fingers moving together -> scroll
                    twoFingerGestureKind = GestureKind.SCROLL
                    handleScrollMove(x0, y0, x1, y1)
                } else if (p0Stationary && move1 >= moveThreshold) {
                    // Pointer 0 is the anchor, pointer 1 drives the cursor
                    twoFingerGestureKind = GestureKind.DRAG
                    dragMovingPointerId = event.getPointerId(1)
                    dragLastX = x1
                    dragLastY = y1
                    onDragStart?.invoke()
                } else if (p1Stationary && move0 >= moveThreshold) {
                    twoFingerGestureKind = GestureKind.DRAG
                    dragMovingPointerId = event.getPointerId(0)
                    dragLastX = x0
                    dragLastY = y0
                    onDragStart?.invoke()
                }
                // else: not enough movement yet to decide, stay UNDECIDED
            }
            GestureKind.SCROLL -> handleScrollMove(x0, y0, x1, y1)
            GestureKind.DRAG -> {
                val idx = event.findPointerIndex(dragMovingPointerId)
                if (idx >= 0) {
                    val x = event.getX(idx)
                    val y = event.getY(idx)
                    val dx = (x - dragLastX).toInt()
                    val dy = (y - dragLastY).toInt()
                    if (dx != 0 || dy != 0) onDragMove?.invoke(dx, dy)
                    dragLastX = x
                    dragLastY = y
                }
            }
            else -> {}
        }
    }

    private fun handleScrollMove(x0: Float, y0: Float, x1: Float, y1: Float) {
        val avgX = (x0 + x1) / 2f
        val avgY = (y0 + y1) / 2f
        val dx = (avgX - lastScrollX).toInt()
        val dy = (avgY - lastScrollY).toInt()
        if (dx != 0 || dy != 0) onTwoFingerScroll?.invoke(dx, dy)
        lastScrollX = avgX
        lastScrollY = avgY
    }
}
