package com.nomagic.magicdraw.openapi.uml;

import com.nomagic.magicdraw.core.Project;
import fakecameo.World;

/** One session at a time (P-SES-001 to P-SES-003). */
public final class SessionManager {
    private static final SessionManager INSTANCE = new SessionManager();

    private SessionManager() {
    }

    public static SessionManager getInstance() {
        return INSTANCE;
    }

    public void createSession(Project project, String name) {
        World.createSession(project, name);
    }

    public void closeSession(Project project) {
        World.closeSession(project);
    }

    public void cancelSession(Project project) {
        World.cancelSession(project);
    }

    public boolean isSessionCreated(Project project) {
        return World.isSessionCreated(project);
    }
}
