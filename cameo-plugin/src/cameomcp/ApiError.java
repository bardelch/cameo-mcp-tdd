package cameomcp;

import java.util.List;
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

    /** {@code parentId} is null for a shape that was to lie directly on the diagram. */
    static ApiError invalidShapeParent(String parentId, String reason) {
        return new ApiError(422, "INVALID_SHAPE_PARENT", "The shape does not belong there: " + reason,
                Json.object("parent_shape_id", parentId, "reason", reason));
    }

    static ApiError ambiguousShape(String field, List<String> shapeIds) {
        return new ApiError(409, "AMBIGUOUS_SHAPE", "Several shapes show this end; say which",
                Json.object("field", field, "shape_ids", shapeIds));
    }

    static ApiError endpointNotOnDiagram(String elementId) {
        return new ApiError(422, "ENDPOINT_NOT_ON_DIAGRAM", "Add a shape for this end first",
                Json.object("element_id", elementId));
    }

    static ApiError suiteNotFound(String id) {
        return new ApiError(404, "SUITE_NOT_FOUND", "No validation suite has this ID", Json.object("suite_id", id));
    }

    static ApiError presentationNotFound(String id) {
        return new ApiError(404, "PRESENTATION_NOT_FOUND", "This is not on the diagram", Json.object("presentation_id", id));
    }

    static ApiError imageTooLarge(String reason, long limit) {
        return new ApiError(422, "IMAGE_TOO_LARGE", "The picture would be too large; try a smaller scale",
                Json.object("reason", reason, "limit", limit));
    }

    static ApiError diagramTooLarge(int limit, int count) {
        return new ApiError(422, "DIAGRAM_TOO_LARGE", "Too much is on this diagram to lay it out",
                Json.object("limit", limit, "count", count));
    }

    static ApiError diagramNotEmpty(int count) {
        return new ApiError(409, "DIAGRAM_NOT_EMPTY", "Lanes come before everything else on a diagram",
                Json.object("shape_count", count));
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
        return new ApiError(422, "INVALID_ENDPOINTS", "A " + type + " cannot join these two: " + reason,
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

    static ApiError unauthorized() {
        return new ApiError(401, "UNAUTHORIZED", "The request does not carry the token that Cameo's notification window shows", Json.object());
    }

    static ApiError readOnlyMode() {
        return new ApiError(403, "READ_ONLY_MODE", "The bridge only reads; whoever starts it decides that", Json.object());
    }

    static ApiError switchedOff(String name) {
        return new ApiError(403, "SWITCHED_OFF", "This is off; only whoever starts Cameo can switch it on",
                Json.object("switch", name));
    }

    static ApiError notApplicable(String type, String name) {
        return new ApiError(422, "NOT_APPLICABLE", "A " + type + " does not have this: " + name,
                Json.object("type", type, "name", name));
    }

    static ApiError invalidValue(String name, String reason) {
        return new ApiError(422, "INVALID_VALUE", "Invalid value for '" + name + "': " + reason,
                Json.object("name", name, "reason", reason));
    }

    /** What is there instead is not told: the client reads it again (G-028). */
    static ApiError notReadable(List<String> reasons) {
        return new ApiError(422, "NOT_READABLE", "Reading this could make Cameo run what is stored in the model, or hold it up",
                Json.object("reasons", reasons));
    }

    static ApiError valueChanged(int index, String name) {
        return new ApiError(409, "VALUE_CHANGED", "Something else is there now; nothing was changed",
                Json.object("index", index, "name", name));
    }

    static ApiError stereotypeNotFound(String stereotype, String profile) {
        return new ApiError(404, "STEREOTYPE_NOT_FOUND", "No such stereotype",
                Json.object("stereotype", stereotype, "profile", profile));
    }

    static ApiError ambiguousStereotype(String stereotype, List<String> profiles) {
        return new ApiError(409, "AMBIGUOUS_STEREOTYPE", "Several stereotypes have this name; say which profile",
                Json.object("stereotype", stereotype, "profiles", profiles));
    }

    static ApiError notSavable(String reason) {
        return new ApiError(409, "PROJECT_NOT_SAVABLE", reason.equals("remote")
                ? "This project is on a server, where the bridge does not commit" : "This project has no file yet",
                Json.object("reason", reason));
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
