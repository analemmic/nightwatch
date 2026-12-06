package com.analemmic.nightwatch.astro

import android.app.Activity
import android.content.Intent

/**
 * A screen opened on top of the scrubber (table, setup). Leaving the app from here (crown, screen timeout) closes the
 * whole app, so the face's center tap always opens a fresh scrubber on today (owner 2026-12-05). Closing this screen
 * (tap, swipe from the left, Done) returns to the screen below as usual.
 */
abstract class ChildActivity : Activity() {
    /** True while a screen we opened ourselves (our setup, the system's permission prompt or settings) is on top. */
    private var away = false

    /** Open another screen on top of this one without ending the session. */
    protected fun openOwn(i: Intent) {
        away = true
        startActivity(i)
    }

    /** Call before something that covers this screen on our behalf without startActivity (requestPermissions). */
    protected fun expectAway() {
        away = true
    }

    override fun onResume() {
        super.onResume()
        away = false
    }

    override fun onStop() {
        super.onStop()
        if (!away && !isFinishing && !isChangingConfigurations) finishAffinity()
    }
}
