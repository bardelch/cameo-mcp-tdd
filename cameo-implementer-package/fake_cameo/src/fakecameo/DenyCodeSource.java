package fakecameo;

import java.security.Permission;

/** A security manager that makes Class.getProtectionDomain() throw for the plugin, and only for it (T-HSK-001-07). */
@SuppressWarnings({"removal", "deprecation"})
public final class DenyCodeSource extends SecurityManager {
    @Override
    public void checkPermission(Permission permission) {
        if (!permission.getName().equals("getProtectionDomain")) {
            return;
        }
        StackTraceElement[] stack = new Throwable().getStackTrace();
        for (int i = 0; i + 1 < stack.length; i++) {
            if (stack[i].getMethodName().equals("getProtectionDomain") && stack[i].getClassName().equals("java.lang.Class")
                    && !stack[i + 1].getClassName().matches("(java|javax|jdk|sun|com\\.sun)\\..*")) {
                throw new SecurityException("a test makes this lookup fail");
            }
        }
    }

    @Override
    public void checkPermission(Permission permission, Object context) {
    }
}
