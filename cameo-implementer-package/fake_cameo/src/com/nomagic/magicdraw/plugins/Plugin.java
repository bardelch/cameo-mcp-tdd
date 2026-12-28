package com.nomagic.magicdraw.plugins;

/** The base class of every Cameo plugin. */
public abstract class Plugin {
    public abstract void init();

    public abstract boolean close();

    public abstract boolean isSupported();
}
