package com.nomagic.magicdraw.core
class Application {
  static final Application INSTANCE = new Application()
  static Application getInstance() { INSTANCE }
  Project project = System.getProperty("stub.project", "yes") == "yes" ? new Project() : null
  Project getProject() { project }
  final com.nomagic.magicdraw.core.project.ProjectsManager projectsManager = new com.nomagic.magicdraw.core.project.ProjectsManager(projects: project == null ? [] : [project])
  GUILog getGUILog() { new GUILog() }
  String getOpenAPIVersion() { "1.2" }
  // Like Cameo 2024x: an obfuscated, non-public class behind a public interface.
  VersionInfo getVersionManager() { new StubVersionManagerImpl() }
}

interface VersionInfo { String getVersion(); String getBuildNumber() }

@groovy.transform.PackageScope
class StubVersionManagerImpl implements VersionInfo {
  String getVersion() { "2024.3.0-stub" }
  String getBuildNumber() { "36" }
}
