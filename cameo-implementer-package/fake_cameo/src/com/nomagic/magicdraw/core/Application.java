package com.nomagic.magicdraw.core;

import fakecameo.World;

/** The jar that holds this class gives cameo_version (CL-HSK-001 B6). */
public final class Application {
    private static final Application INSTANCE = new Application();

    private Application() {
    }

    public static Application getInstance() {
        return INSTANCE;
    }

    /** The open project, or null when there is none. */
    public Project getProject() {
        return World.project();
    }
}
