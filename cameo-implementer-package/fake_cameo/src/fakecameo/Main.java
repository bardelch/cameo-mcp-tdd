package fakecameo;

import com.nomagic.magicdraw.openapi.uml.SessionManager;
import com.nomagic.magicdraw.plugins.Plugin;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element;
import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.io.PrintStream;
import java.nio.charset.StandardCharsets;
import java.security.CodeSource;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import javax.swing.SwingUtilities;

/**
 * Starts the fake Cameo with one plugin: Main PLUGIN_CLASS SCENARIO PROJECT_FILE [suite]
 *
 * It calls the plugin's init() first and opens the project afterwards, because Cameo starts its plugins before anyone
 * opens a project. Then it reads one command per line from stdin and answers each with one line of JSON on stdout.
 * It stops when stdin ends. What the plugin prints goes to stderr.
 */
public final class Main {
    private static final PrintStream OUT = System.out;
    private static Plugin plugin;
    private static String pluginClass;

    private Main() {
    }

    public static void main(String[] args) throws Exception {
        System.setOut(System.err);
        Map<String, Object> hello = new LinkedHashMap<>();
        try {
            plugin = load(args[0], ClassLoader.getSystemClassLoader());
            pluginClass = args[0];
            if (!plugin.isSupported()) {
                throw new IllegalStateException("the plugin's isSupported() returned false");
            }
            plugin.init();
        } catch (Throwable t) {
            t.printStackTrace();
            hello.put("error", "the plugin did not start: " + t);
            answer(hello);
            System.exit(1);
            return;
        }
        if (!args[1].equals("no-project")) {
            SwingUtilities.invokeAndWait(() -> World.openProject(args[1].equals("sysml-project"), args[2]));
            hello.put("root_id", World.root().getID());
            hello.put("read_only_id", World.anAttachedElement());
            hello.put("suite_id", args.length > 3 ? World.plantSuite() : null);
        }
        hello.put("ready", true);
        answer(hello);
        BufferedReader in = new BufferedReader(new InputStreamReader(System.in, StandardCharsets.UTF_8));
        for (String line = in.readLine(); line != null; line = in.readLine()) {
            Map<String, Object> reply = new LinkedHashMap<>();
            try {
                run(line.trim().split(" "));
                reply.putAll(World.state());
            } catch (Throwable t) {
                reply.put("error", String.valueOf(t));
            }
            answer(reply);
        }
        System.exit(0);
    }

    private static Plugin load(String name, ClassLoader loader) throws Exception {
        return (Plugin) Class.forName(name, true, loader).getDeclaredConstructor().newInstance();
    }

    /** Defines the plugin's classes again, and takes everything of Java and of Cameo from where it is. */
    private static final class Fresh extends ClassLoader {
        Fresh() {
            super(ClassLoader.getSystemClassLoader());
        }

        @Override
        protected Class<?> loadClass(String name, boolean resolve) throws ClassNotFoundException {
            synchronized (getClassLoadingLock(name)) {
                Class<?> known = findLoadedClass(name);
                if (known != null) {
                    return known;
                }
                Class<?> there = super.loadClass(name, resolve);
                CodeSource source = there.getProtectionDomain().getCodeSource();
                CodeSource cameo = Main.class.getProtectionDomain().getCodeSource();
                if (source == null || cameo != null && source.getLocation().equals(cameo.getLocation())) {
                    return there;
                }
                try (InputStream in = getResourceAsStream(name.replace('.', '/') + ".class")) {
                    byte[] bytes = in.readAllBytes();
                    return defineClass(name, bytes, 0, bytes.length, there.getProtectionDomain());
                } catch (IOException e) {
                    throw new ClassNotFoundException(name, e);
                }
            }
        }
    }

    private static void run(String[] command) throws Exception {
        switch (command[0]) {
            case "state":
                break;
            case "hold-edt":
                World.holdEdt();
                break;
            case "hold-edit":
                World.holdEdit();
                break;
            case "release":
                World.release();
                break;
            case "fail-close":
                if (!java.util.List.of("open", "closed", "rolled-back").contains(command[1])) {
                    throw new IllegalArgumentException("fail-close open, closed or rolled-back");
                }
                World.failClose(command[1], command.length > 2 ? Integer.parseInt(command[2]) : 1);
                break;
            case "fail-draw":                            // the next shape or path is null, or gone when the session closes
                if (!java.util.List.of("null", "vanishes").contains(command[1])) {
                    throw new IllegalArgumentException("fail-draw null or vanishes");
                }
                World.failDraw(command[1]);
                break;
            case "suites":                               // a used "House library" and a package "Company rules", each with a suite
                SwingUtilities.invokeAndWait(Validation::plantSuites);
                break;
            case "ignore":                               // the user ignores what Cameo finds at this element
                Validation.ignore(command[1]);
                break;
            case "nameless":                             // in this package a class and an attribute without a name, and an empty requirement
                SwingUtilities.invokeAndWait(() -> Validation.plantNameless(command[1]));
                break;
            case "loose-finding":                        // the next validation also finds something without a rule or an element
                Validation.looseFinding();
                break;
            case "traces":                               // a package "Traced" with Abstractions as a person can draw them
                SwingUtilities.invokeAndWait(Validation::plantTraces);
                break;
            case "fail-canvas":                          // the next layout is "false", route or reset of labels "elsewhere", picture "null" or "noisy"; a shape "stays"
                if (!java.util.List.of("false", "elsewhere", "null", "noisy", "stays").contains(command[1])) {
                    throw new IllegalArgumentException("fail-canvas false, elsewhere, null, noisy or stays");
                }
                Canvas.failNext(command[1]);
                break;
            case "surprise":                             // the next edit of a drawing also changes the model
                Canvas.surprise(command[1]);
                break;
            case "show":                                 // the user opens a diagram and selects these on it
                Canvas.show(command[1], java.util.List.of(command).subList(2, command.length));
                break;
            case "drag-labels":                          // the user drags the labels of this path on this diagram, by x and y
                Canvas.dragLabels(command[1], command[2], Integer.parseInt(command[3]), Integer.parseInt(command[4]));
                break;
            case "select-tree":                          // the user selects these elements in the containment tree
                Canvas.selectInTree(java.util.List.of(command).subList(1, command.length));
                break;
            case "crowd":                                // a diagram "Crowded" with so many text boxes on it
                SwingUtilities.invokeAndWait(() -> Canvas.plantCrowd(Integer.parseInt(command[1])));
                break;
            case "drawings":                             // a package "Drawn" with diagrams that a person made
                SwingUtilities.invokeAndWait(World::plantDrawings);
                break;
            case "structure":                            // a package "Opened" with parts in parts, Connectors and flows that a person made
                SwingUtilities.invokeAndWait(() -> Structures.plant(World.rootElement()));
                break;
            case "behavior":                             // a package "Acted" with an activity and a state machine that a person drew
                SwingUtilities.invokeAndWait(() -> Structures.plantBehavior(World.rootElement()));
                break;
            case "nodes":                                // a package "Deployed" with a Node, an Artifact and the like
                SwingUtilities.invokeAndWait(() -> Structures.plantNodes(World.rootElement()));
                break;
            case "unload":                               // every diagram, as after opening the project again
                World.unload();
                break;
            case "fail-edit":
                World.failEdit(Integer.parseInt(command[1]));
                break;
            case "delete-more":                          // the next delete also takes the element "Bystander" beside it; made up
                World.deleteMore();
                break;
            case "sync":                                 // returns once everything queued on the user interface thread ran
                SwingUtilities.invokeAndWait(() -> { });
                break;
            case "open-session":                         // somebody else's session, with one change in it
                SwingUtilities.invokeAndWait(() -> {
                    SessionManager.getInstance().createSession(World.project(), "somebody else");
                    Element theirs = World.create(com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Package.class);
                    World.setName(FakeElement.of(theirs), "Theirs");
                    World.addElement(theirs, World.root());
                });
                break;
            case "close-session":
                SwingUtilities.invokeAndWait(() -> SessionManager.getInstance().closeSession(World.project()));
                break;
            case "rename":                               // by the user; also while the thread is held
                World.rename(command[1], command[2]);
                break;
            case "move":
                World.move(command[1], command[2]);
                break;
            case "switch-project":                       // to another project with the same IDs, and back; also while the thread is held
                World.switchProject();
                break;
            case "own-stereotype":                       // the user's own, with the name of one of SysML's
                SwingUtilities.invokeAndWait(() -> World.plantStereotype(command[1]));
                break;
            case "relations":                            // a package "Wired" with one of every relationship in it
                SwingUtilities.invokeAndWait(World::plantRelations);
                break;
            case "machine":                              // a package "Handmade" with a state machine and texts in it
                SwingUtilities.invokeAndWait(World::plantMachine);
                break;
            case "languages":                            // a package "Translated" with every text a client can set, each in two languages
                SwingUtilities.invokeAndWait(World::plantLanguages);
                break;
            case "uses":                                 // a package "Drawn by hand" with Associations, conditions and notes
                SwingUtilities.invokeAndWait(World::plantUses);
                break;
            case "many":                                 // a package "Vast" with so many Classes
                SwingUtilities.invokeAndWait(() -> World.plantMany(Integer.parseInt(command[1])));
                break;
            case "fail-feature":                         // from now on reading this feature through EMF throws
                Features.fail(command[1]);
                break;
            case "lock":                                 // this one element can no longer be edited
                World.lock(command[1]);
                break;
            case "labels":                               // a package "Labelled" with a profile that has tags of every kind
                SwingUtilities.invokeAndWait(World::plantLabels);
                break;
            case "fail-save":                            // the next save returns false, or throws
                if (!java.util.List.of("false", "throws").contains(command[1])) {
                    throw new IllegalArgumentException("fail-save false or throws");
                }
                World.failSave(command[1]);
                break;
            case "no-file":                              // from now on the project is one that was never saved
                World.loseFile();
                break;
            case "remote":                               // from now on the project is one on a server
                World.makeRemote();
                break;
            case "library":                              // a used "Library" with the classes "Library base" and "Library part"
                SwingUtilities.invokeAndWait(World::plantLibrary);
                break;
            case "own-requirement":                      // a stereotype "houseRequirement" that specializes SysML's Requirement
                SwingUtilities.invokeAndWait(World::plantOwnRequirement);
                break;
            case "own-rule":                             // a Constraint "Own rule", whose stereotype specializes validationRule
                SwingUtilities.invokeAndWait(World::plantOwnRule);
                break;
            case "table":                                // a package "Tabled" with a table that a person set up; see Tables.plant
                SwingUtilities.invokeAndWait(() -> Tables.plant(java.util.List.of(command).subList(1, command.length)));
                break;
            case "matrix":                               // a package "Crossed" with a matrix that a person set up; see Matrices.plant
                SwingUtilities.invokeAndWait(() -> Matrices.plant(java.util.List.of(command).subList(1, command.length)));
                break;
            case "fail-matrix":                          // the next time this is set, such as rowScope, its first item is lost; "direct": the next new one has no direct criterion
                if (!java.util.List.of("rowElementType", "columnElementType", "rowScope", "columnScope", "dependencyCriteria", "direct").contains(command[1])) {
                    throw new IllegalArgumentException("fail-matrix with a tag of MatrixFilter or DependencyMatrix, or direct");
                }
                Matrices.failNext(command[1]);
                break;
            case "fail-table":                           // the next time the "types", the "scope" or the "columns" of a table are set, the last one is lost
                if (!java.util.List.of("types", "scope", "columns").contains(command[1])) {
                    throw new IllegalArgumentException("fail-table types, scope or columns");
                }
                Tables.failNext(command[1]);
                break;
            case "close-plugin":                         // what Cameo does when it exits
                if (!plugin.close()) {
                    throw new IllegalStateException("the plugin's close() returned false");
                }
                break;
            case "reload-plugin":                        // closed and loaded again with new classes, as a loader for development does
                if (!plugin.close()) {
                    throw new IllegalStateException("the plugin's close() returned false");
                }
                plugin = load(pluginClass, new Fresh());
                plugin.init();
                break;
            case "undo":
                SwingUtilities.invokeAndWait(World::undo);
                break;
            default:
                throw new IllegalArgumentException("unknown command " + command[0]);
        }
    }

    private static void answer(Map<String, Object> reply) {
        StringBuilder line = new StringBuilder();
        write(reply, line);
        OUT.println(line);
        OUT.flush();
    }

    private static void write(Object value, StringBuilder out) {
        if (value instanceof Map) {
            String separator = "{";
            for (Map.Entry<?, ?> e : ((Map<?, ?>) value).entrySet()) {
                out.append(separator);
                write(e.getKey(), out);
                out.append(':');
                write(e.getValue(), out);
                separator = ",";
            }
            out.append(separator.equals("{") ? "{}" : "}");
        } else if (value instanceof List) {
            String separator = "[";
            for (Object item : (List<?>) value) {
                out.append(separator);
                write(item, out);
                separator = ",";
            }
            out.append(separator.equals("[") ? "[]" : "]");
        } else if (value instanceof String) {
            out.append('"');
            for (char c : ((String) value).toCharArray()) {
                out.append(c < 32 || c > 126 || c == '"' || c == '\\' ? String.format("\\u%04x", (int) c) : String.valueOf(c));
            }
            out.append('"');
        } else {
            out.append(value);
        }
    }
}
