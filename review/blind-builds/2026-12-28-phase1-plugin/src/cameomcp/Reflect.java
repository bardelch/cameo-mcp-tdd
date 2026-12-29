package cameomcp;

import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Modifier;
import java.util.ArrayList;
import java.util.Collection;
import java.util.List;

/**
 * Calls UML getters that the fake Cameo does not declare, so that the same source compiles against both.
 * An object without the getter gives nothing: in a real Cameo that means its metaclass has no such property.
 */
final class Reflect {
    private Reflect() {
    }

    /** The value of a getter without arguments, or null. */
    static Object get(Object target, String name) {
        Method method = find(target.getClass(), name);
        if (method == null) {
            return null;
        }
        try {
            return method.invoke(target);
        } catch (IllegalAccessException e) {
            throw new IllegalStateException(e);
        } catch (InvocationTargetException e) {
            if (e.getCause() instanceof RuntimeException cause) {
                throw cause;
            }
            throw new IllegalStateException(e.getCause());
        }
    }

    /** A getter's value as a list: empty when absent, one item when it is not a collection. */
    static List<Object> all(Object target, String name) {
        Object value = get(target, name);
        List<Object> list = new ArrayList<>();
        if (value instanceof Collection<?> items) {
            list.addAll(items);
        } else if (value != null) {
            list.add(value);
        }
        return list;
    }

    /** The method as declared by a public type, since implementation classes need not be accessible. */
    private static Method find(Class<?> type, String name) {
        if (type == null) {
            return null;
        }
        if (Modifier.isPublic(type.getModifiers())) {
            try {
                Method method = type.getMethod(name);
                if (Modifier.isPublic(method.getDeclaringClass().getModifiers())) {
                    return method;
                }
            } catch (NoSuchMethodException e) {
                return null;
            }
        }
        for (Class<?> parent : type.getInterfaces()) {
            Method method = find(parent, name);
            if (method != null) {
                return method;
            }
        }
        return find(type.getSuperclass(), name);
    }
}
