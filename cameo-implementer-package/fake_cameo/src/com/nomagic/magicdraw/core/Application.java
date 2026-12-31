package com.nomagic.magicdraw.core;

import com.nomagic.magicdraw.core.project.ProjectsManager;
import com.nomagic.magicdraw.ui.MainFrame;
import fakecameo.World;

/** The jar that holds this class gives cameo_version (CL-HSK-001 B6). */
public final class Application {
    private static final Application INSTANCE = new Application();

    private final ProjectsManager projects = new ProjectsManager();
    private final MainFrame window = new MainFrame();
    private final GUILog log = new GUILog();

    private Application() {
    }

    public static Application getInstance() {
        return INSTANCE;
    }

    /** The open project, or null when there is none. */
    public Project getProject() {
        return World.project();
    }

    public GUILog getGUILog() {
        return log;
    }

    public MainFrame getMainFrame() {
        return window;
    }

    public ProjectsManager getProjectsManager() {
        return projects;
    }
}
