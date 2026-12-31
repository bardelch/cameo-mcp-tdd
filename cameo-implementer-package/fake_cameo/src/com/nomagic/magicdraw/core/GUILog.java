package com.nomagic.magicdraw.core;

/** Cameo's notification window. The fake writes to stderr. */
public final class GUILog {
    GUILog() {
    }

    public void log(String message) {
        System.err.println("[notification window] " + message);
    }
}
