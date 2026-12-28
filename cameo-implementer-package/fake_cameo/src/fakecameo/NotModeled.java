package fakecameo;

/**
 * Thrown where no reviewed probe says what Cameo does. It is not Cameo's answer: a plugin that gets here relies on
 * something the contract does not promise. Every one is also recorded and fails the test that caused it.
 */
public final class NotModeled extends UnsupportedOperationException {
    private static final long serialVersionUID = 1L;

    NotModeled(String what) {
        super("not modeled by the fake Cameo: " + what);
    }
}
