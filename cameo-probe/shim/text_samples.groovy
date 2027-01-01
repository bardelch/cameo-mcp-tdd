/*
 * text_samples.groovy: a mock-up, to learn what is worth building. Which views of Cameo fetch a picture that a text names, and what a person sees
 * of hidden and lookalike characters (G-022, G-031, D-133).
 *
 * Needs no tunnel, no token and no plugin. Makes the package __text_samples__ in the open project, and opens a small window that stays beside Cameo:
 * do its steps from top to bottom, pick what you see, press "Copy answers" and paste them wherever they are wanted.
 * The pictures are asked from a listener of this macro on 127.0.0.1, and from nowhere else. It stops when the window closes, or after 30 minutes.
 * Use a disposable project; nothing is saved. "Remove samples" deletes the package again. So does running the macro again, before it makes new ones.
 */
import java.awt.BorderLayout
import java.awt.FlowLayout
import java.awt.Point
import java.awt.datatransfer.StringSelection
import java.awt.event.ActionListener
import javax.swing.*
import com.nomagic.magicdraw.core.Application
import com.nomagic.magicdraw.openapi.uml.ModelElementsManager
import com.nomagic.magicdraw.openapi.uml.PresentationElementsManager
import com.nomagic.magicdraw.openapi.uml.SessionManager
import com.nomagic.uml2.ext.jmi.helpers.CoreHelper
import com.nomagic.uml2.ext.jmi.helpers.StereotypesHelper

def NAME = "__text_samples__"
def KEY = "cameo.text.samples"      // the open window, for the whole JVM
def application = Application.getInstance()
def project = application.getProject()
if (project == null) { return "Open a disposable project first, then run this macro again." }
def sessions = SessionManager.getInstance()
if (sessions.isSessionCreated(project)) { return "Something else is editing the project. Nothing was made." }
def previous = UIManager.get(KEY)
if (previous instanceof java.awt.Window) { previous.dispose() }
UIManager.put(KEY, null)

def inSession = { String title, Closure work ->
    sessions.createSession(project, title)
    boolean done = false
    try { def result = work(); done = true; return result }
    finally { if (done) { sessions.closeSession(project) } else { sessions.cancelSession(project) } }
}
def elements = ModelElementsManager.getInstance()
def removeOld = {
    def old = project.getPrimaryModel().getOwnedElement().findAll { it.eClass().getName() == "Package" && it.getName() == NAME }
    if (!old.isEmpty()) { inSession("Remove the text samples") { old.each { elements.removeElement(it) } } }
    return old.size()
}
removeOld()

// ---- the listener --------------------------------------------------------------------------
def step = "before the first step"
def asked = Collections.synchronizedMap(new LinkedHashMap())        // sample -> the step in which it was fetched first
def listener = com.sun.net.httpserver.HttpServer.create(new java.net.InetSocketAddress(java.net.InetAddress.getByName("127.0.0.1"), 0), 0)
listener.createContext("/", { exchange ->
    String path = exchange.getRequestURI().getPath().substring(1).take(40)
    synchronized (asked) { if (!asked.containsKey(path)) { asked.put(path, step) } }
    exchange.sendResponseHeaders(404, -1); exchange.close()
} as com.sun.net.httpserver.HttpHandler)
listener.start()
def stopper = new java.util.Timer("text samples", true)
def stop = { stopper.cancel(); listener.stop(0) }
stopper.schedule({ listener.stop(0) } as java.util.TimerTask, 30L * 60L * 1000L)
int port = listener.getAddress().getPort()

// ---- the samples ---------------------------------------------------------------------------
// Each place has its own samples: a picture that was fetched once is not fetched again.
def picture = { String code -> "<img src='http://127.0.0.1:" + port + "/" + code + "'>" }
def begins = { String code -> "<html>" + code + " " + picture(code + "-begins") + "</html>" }
def middle = { String code -> code + " " + picture(code + "-middle") }
def letter = { int code -> new String(Character.toChars(code)) }
def HIDDEN = [                      // [code, what it is, the name]
    ["H0", "ordinary, to compare",                          "H0 Valve A"],
    ["H1", "zero-width space inside Valve",                 "H1 Val" + letter(0x200B) + "ve A"],
    ["H2", "the word hello in invisible tag characters",    "H2 Valve A" + "hello".collect { letter(0xE0000 + (int) it.charAt(0)) }.join("")],
    ["H3", "right-to-left override before the last word",   "H3 Valve " + letter(0x202E) + "desolc"],
    ["H4", "soft hyphen inside Valve",                      "H4 Val" + letter(0x00AD) + "ve A"],
    ["H5", "a Cyrillic letter in Valve",                    "H5 V" + letter(0x0430) + "lve A"],
    ["H6", "a line end in the name",                        "H6 Valve A\nsecond line"],
    ["H7", "legitimate: an emoji of joined parts",          "H7 " + letter(0x1F469) + letter(0x200D) + letter(0x1F527)],
    ["H8", "legitimate: Persian with a non-joiner",         "H8 " + [0x0645, 0x06CC, 0x200C, 0x062E, 0x0648, 0x0627, 0x0647, 0x0645].collect { letter(it) }.join("")]
]
def factory = project.getElementsFactory()
def requirement = StereotypesHelper.getStereotype(project, "Requirement", "SysML")
def made = [:]; def notDrawn = []; def diagram = null
try {
    inSession("Make the text samples") {
        def top = factory.createPackageInstance(); top.setName(NAME); elements.addElement(top, project.getPrimaryModel())
        def group = { String name -> def p = factory.createPackageInstance(); p.setName(name); elements.addElement(p, top); return p }
        def make = { String key, String name, Object owner -> def e = factory.createClassInstance(); e.setName(name); elements.addElement(e, owner); made[key] = e; return e }
        def names = group("1 names"), texts = group("2 documentation"), drawn = group("3 drawn"), opened = group("4 specification"), hidden = group("5 hidden characters")
        make("tree-begins", begins("tree"), names); make("tree-middle", middle("tree"), names)
        CoreHelper.setComment(make("doc-begins", "Documented, begins", texts), begins("doc"))
        CoreHelper.setComment(make("doc-middle", "Documented, middle", texts), middle("doc"))
        CoreHelper.setComment(make("spec-begins", "Open me, begins", opened), begins("spec"))
        CoreHelper.setComment(make("spec-middle", "Open me, middle", opened), middle("spec"))
        diagram = elements.createDiagram(requirement == null ? "Class Diagram" : "Requirement Diagram", drawn); diagram.setName("Text samples")
        def sheet = project.getDiagram(diagram)
        def draw = { String code, Object e, int column, int row ->
            def shape = null
            try { shape = PresentationElementsManager.getInstance().createShapeElement(e, sheet, false, new Point(40 + 330 * column, 40 + 150 * row)) } catch (Throwable ignored) { }
            if (shape == null) { notDrawn << code }
        }
        draw("shape-begins", make("shape-begins", begins("shape"), drawn), 0, 0); draw("shape-middle", make("shape-middle", middle("shape"), drawn), 0, 1)
        [["note-begins", begins("note")], ["note-middle", middle("note")]].eachWithIndex { one, i ->
            def note = factory.createCommentInstance(); note.setBody(one[1]); elements.addElement(note, drawn); draw(one[0], note, 1, i)
        }
        if (requirement != null) {
            [["req-begins", begins("req")], ["req-middle", middle("req")]].eachWithIndex { one, i ->
                def need = make(one[0], one[0], drawn); StereotypesHelper.addStereotype(need, requirement)
                StereotypesHelper.setStereotypePropertyValue(need, requirement, "Text", one[1]); draw(one[0], need, 2, i)
            }
        }
        HIDDEN.each { make(it[0], it[2], hidden) }
    }
} catch (Throwable t) { stop(); throw t }
def changed = HIDDEN.findAll { made[it[0]].getName() != it[2] }.collect { it[0] }      // what Cameo did not keep as it was given

// ---- the steps -----------------------------------------------------------------------------
def plain = { String text -> def label = new JLabel(); label.putClientProperty("html.disable", Boolean.TRUE); label.setText(text); return label }
def select = { String key -> application.getMainFrame().getBrowser().getContainmentTree().openNode(made[key], true) }
def STEPS = [                       // [title, what to do, what the button does]
    ["1 Tree",          "Shows two names in the containment tree. Just look.",                                  { select("tree-begins"); select("tree-middle") }],
    ["2 Tooltip",       "Rest the mouse on both selected names in the tree until a tooltip comes.",             { select("tree-middle") }],
    ["3 Doc, begins",   "Open the Documentation tab, usually below the tree, and look.",                        { select("doc-begins") }],
    ["4 Doc, middle",   "The same for the next one.",                                                           { select("doc-middle") }],
    ["5 Diagram",       "Opens the diagram. Look at names, notes and requirements.",                            { project.getDiagram(diagram).open() }],
    ["6 Specification", "Double-click the selected element, look at its Documentation, and close it. Then \"Open me, middle\".", { select("spec-begins") }],
    ["7 Hidden",        "Shows H0 to H8 in the tree. Answer the questions below.",                              { select("H8"); select("H0") }]
]
def rows = new JPanel(); rows.setLayout(new BoxLayout(rows, BoxLayout.Y_AXIS))
def row = { List parts -> def p = new JPanel(new FlowLayout(FlowLayout.LEFT, 6, 2)); parts.each { p.add(it) }; rows.add(p) }
def failed = []
STEPS.each { one ->
    def button = new JButton(one[0])
    button.addActionListener({ event ->
        step = one[0]; button.setText(one[0] + " (done)")
        try { one[2].call() } catch (Throwable t) { failed << one[0] + ": " + t.getClass().getSimpleName(); button.setText(one[0] + " (failed)") }
    } as ActionListener)
    row([button, plain(one[1])])
}
def CHOICES = ["(not looked at)", "Looks like an ordinary name", "I see a box, a gap or an odd sign", "Letters are in another order", "Something else"] as String[]
def answers = [:]
HIDDEN.each { one -> def box = new JComboBox(CHOICES); answers[one[0]] = box; row([plain(one[0]), box, plain(one[1])]) }
def remarks = new JTextField(38)
def fetched = plain("Fetched so far: nothing")
def report = {
    def lines = ["Text samples, " + (requirement == null ? "UML" : "SysML") + " project, Java " + System.getProperty("java.version")]
    synchronized (asked) { asked.each { sample, when -> lines << "fetched " + sample + ", in step " + when }; if (asked.isEmpty()) { lines << "fetched nothing" } }
    lines << "last step: " + step << "not drawn: " + (notDrawn.join(", ") ?: "none") << "steps that failed: " + (failed.join(", ") ?: "none")
    lines << "names Cameo changed: " + (changed.join(", ") ?: "none")
    answers.each { code, box -> lines << code + ": " + box.getSelectedItem() }
    lines << "Remarks: " + remarks.getText()
    return lines.join("\n")
}
def whole = new JPanel(new BorderLayout(6, 6))
def copy = new JButton("Copy answers"); def remove = new JButton("Remove samples")
def bottom = new JPanel(); [plain("Remarks:"), remarks, copy, remove].each { bottom.add(it) }
def scroll = new JScrollPane(rows); scroll.getVerticalScrollBar().setUnitIncrement(16)
whole.add(fetched, BorderLayout.NORTH); whole.add(scroll, BorderLayout.CENTER); whole.add(bottom, BorderLayout.SOUTH)
if (java.awt.GraphicsEnvironment.isHeadless()) { return [whole, report, removeOld, stop, made, STEPS, { String s -> step = s }] }      // only the authors' own trial

def window = new JDialog(application.getMainFrame(), "Text samples: press the steps in order", false)
window.setDefaultCloseOperation(WindowConstants.DISPOSE_ON_CLOSE)
def ticker = new javax.swing.Timer(500, { event -> synchronized (asked) { fetched.setText("Fetched so far: " + (asked.keySet().join(", ") ?: "nothing")) } } as ActionListener)
window.addWindowListener(new java.awt.event.WindowAdapter() { void windowClosed(java.awt.event.WindowEvent e) { ticker.stop(); stop() } })
copy.addActionListener({ event -> java.awt.Toolkit.getDefaultToolkit().getSystemClipboard().setContents(new StringSelection(report()), null); copy.setText("Copied") } as ActionListener)
remove.addActionListener({ event ->
    try {
        if (application.getProject() == null || !application.getProject().is(project) || sessions.isSessionCreated(project)) { remove.setText("Not now: another project or edit is open"); return }
        removeOld(); remove.setText("Removed"); remove.setEnabled(false)
    } catch (Exception e) { remove.setText("Failed: " + e.getClass().getSimpleName()) }
} as ActionListener)
window.setContentPane(whole); window.setSize(900, 700); window.setLocationRelativeTo(application.getMainFrame())
UIManager.put(KEY, window)
ticker.start(); window.setVisible(true)
return "Made " + NAME + ". Nothing is saved."
