package {{PACKAGE}}.common;

/** Thrown when an entity does not exist or the user may not see it (rendered as 404 problem+json). */
public class NotFoundException extends RuntimeException {
    public NotFoundException(String message) {
        super(message);
    }
}
