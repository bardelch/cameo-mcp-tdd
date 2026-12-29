package com.nomagic.magicdraw.core.project
import com.nomagic.magicdraw.core.*
// After the vendor's Javadoc. It does not say whether a loaded project becomes the active one: here it does not.
class ProjectsManager {
  List<Project> projects = []
  List<Project> getProjects() { new ArrayList(projects) }
  Project getActiveProject() { Application.getInstance().getProject() }
  void loadProject(ProjectDescriptor descriptor, boolean silent) { projects << new Project(fileName: new File(descriptor.location).getPath()) }
  void setActiveProject(Project project) { Application.getInstance().project = project }
}
