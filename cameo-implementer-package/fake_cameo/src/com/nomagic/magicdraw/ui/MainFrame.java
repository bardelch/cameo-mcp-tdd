package com.nomagic.magicdraw.ui;

import com.nomagic.magicdraw.ui.browser.Browser;

/** Cameo's window. */
public final class MainFrame {
    private final Browser browser = new Browser();

    /** The model browser; it can be null (vendor's Javadoc). */
    public Browser getBrowser() {
        return browser;
    }
}
