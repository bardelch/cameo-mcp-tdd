package com.nomagic.magicdraw.core.project
class ProjectDescriptorsFactory {
  static ProjectDescriptor createProjectDescriptor(URI location) { new ProjectDescriptor(location: location) }
}
class ProjectDescriptor { URI location }
