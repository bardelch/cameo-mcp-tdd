package cameomcp;

import java.util.Map;

/** A refusal that becomes the G-001 failure envelope. */
final class ApiError extends RuntimeException {
    private static final long serialVersionUID = 1L;

    final int status;
    final String code;
    final transient Map<String, Object> details;

    private ApiError(int status, String code, String message, Map<String, Object> details) {
        super(message, null, false, false);
        this.status = status;
        this.code = code;
        this.details = details;
    }

    static ApiError invalid(String reason) {
        return new ApiError(400, "INVALID_REQUEST", "Invalid request: " + reason, Json.object("reason", reason));
    }

    static ApiError invalid(String field, String reason) {
        return new ApiError(400, "INVALID_REQUEST", "Invalid field '" + field + "': " + reason,
                Json.object("field", field, "reason", reason));
    }

    static ApiError unsupportedType(String type) {
        return new ApiError(400, "UNSUPPORTED_TYPE", "Unsupported type", Json.object("type", type));
    }

    static ApiError routeNotFound() {
        return new ApiError(404, "ROUTE_NOT_FOUND", "No such route", Json.object());
    }

    static ApiError methodNotAllowed() {
        return new ApiError(405, "METHOD_NOT_ALLOWED", "Method not allowed on this route", Json.object());
    }

    static ApiError noProject() {
        return new ApiError(409, "NO_ACTIVE_PROJECT", "No project is open", Json.object());
    }

    static ApiError projectChanged() {
        return new ApiError(409, "PROJECT_CHANGED",
                "Another project is open now; read the project and its elements again", Json.object());
    }

    static ApiError previewOutdated() {
        return new ApiError(409, "PREVIEW_OUTDATED",
                "The delete would not remove what the preview showed; preview again", Json.object());
    }

    static ApiError sessionConflict() {
        return new ApiError(409, "SESSION_CONFLICT", "A session is already open in Cameo", Json.object());
    }

    static ApiError parentNotFound(String id) {
        return new ApiError(404, "PARENT_NOT_FOUND", "Parent not found", Json.object("parent_id", id));
    }

    static ApiError elementNotFound(String id) {
        return new ApiError(404, "ELEMENT_NOT_FOUND", "Element not found", Json.object("id", id));
    }

    static ApiError diagramNotFound(String id) {
        return new ApiError(404, "DIAGRAM_NOT_FOUND", "Diagram not found", Json.object("id", id));
    }

    static ApiError alreadyOnDiagram(String elementId, String presentationId) {
        return new ApiError(409, "ALREADY_ON_DIAGRAM", "This element is on the diagram already",
                Json.object("element_id", elementId, "presentation_id", presentationId));
    }

    static ApiError notAllowedOnDiagram(String elementType, String diagramType) {
        return new ApiError(422, "ELEMENT_NOT_ALLOWED_ON_DIAGRAM", "This diagram does not show a " + elementType,
                Json.object("element_type", elementType, "diagram_type", diagramType));
    }

    static ApiError endpointNotOnDiagram(String elementId) {
        return new ApiError(422, "ENDPOINT_NOT_ON_DIAGRAM", "Add a shape for this end first",
                Json.object("element_id", elementId));
    }

    static ApiError profileMissingForDiagram(String diagramType) {
        return new ApiError(422, "REQUIRED_PROFILE_MISSING", "The SysML profile is needed for this diagram",
                Json.object("diagram_type", diagramType));
    }

    static ApiError profileMissing(String stereotype) {
        return new ApiError(422, "REQUIRED_PROFILE_MISSING", "The SysML profile is needed for this type",
                Json.object("stereotype", stereotype));
    }

    static ApiError invalidParent(String type, String parentType) {
        return new ApiError(422, "INVALID_PARENT_FOR_TYPE", "A " + type + " cannot be owned by a " + parentType,
                Json.object("type", type, "parent_type", parentType));
    }

    static ApiError invalidEndpoints(String type, String sourceType, String targetType, String reason) {
        return new ApiError(422, "INVALID_ENDPOINTS", reason.equals("cycle")
                ? "An element would become its own ancestor" : "A " + type + " cannot join these two types",
                Json.object("type", type, "source_type", sourceType, "target_type", targetType, "reason", reason));
    }

    static ApiError protectedElement(String id) {
        return new ApiError(422, "PROTECTED_ELEMENT", "This element is protected", Json.object("id", id));
    }

    static ApiError readOnly(String id) {
        return new ApiError(422, "ELEMENT_READ_ONLY", "This element is read-only", Json.object("id", id));
    }

    static ApiError protectedStereotype(String stereotype, String id) {
        return new ApiError(422, "PROTECTED_STEREOTYPE", "The bridge does not change what Cameo may run",
                Json.object("stereotype", stereotype, "id", id));
    }

    static ApiError timeout(boolean started) {
        return new ApiError(504, "TIMEOUT", started ? "The write is still running and may commit"
                : "The write did not start and was cancelled", Json.object("started", started));
    }

    static ApiError busy() {
        return new ApiError(503, "BUSY", "Too many requests at once; nothing was done, so try again", Json.object());
    }

    static ApiError internal() {
        return new ApiError(500, "INTERNAL_ERROR", "Unexpected failure; see Cameo's log", Json.object());
    }
}
