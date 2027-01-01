/*
 * html_samples.groovy: shows where Cameo draws HTML, for a person to judge (G-031, D-133).
 *
 * Needs no tunnel, no token and no plugin. Makes the package __html_samples__ in the open project, with one diagram, and opens a small window
 * that stays beside Cameo: pick what you see for each sample, then press "Copy answers" and paste them wherever they are wanted.
 * The samples hold bold and red text only: no picture, no address. Use a disposable project; nothing is saved.
 * "Remove samples" deletes the package again. So does running the macro again, before it makes new ones.
 */
import java.awt.BorderLayout
import java.awt.GridBagConstraints
import java.awt.GridBagLayout
import java.awt.Insets
import java.awt.Point
import java.awt.datatransfer.StringSelection
import javax.swing.*
import com.nomagic.magicdraw.core.Application
import com.nomagic.magicdraw.openapi.uml.ModelElementsManager
import com.nomagic.magicdraw.openapi.uml.PresentationElementsManager
import com.nomagic.magicdraw.openapi.uml.SessionManager
import com.nomagic.uml2.ext.jmi.helpers.CoreHelper
import com.nomagic.uml2.ext.jmi.helpers.StereotypesHelper

def NAME = "__html_samples__"
def KEY = "cameo.html.samples"      // the open window, for the whole JVM
def application = Application.getInstance()
def project = application.getProject()
if (project == null) { return "Open a disposable project first, then run this macro again." }
def sessions = SessionManager.getInstance()
if (sessions.isSessionCreated(project)) { return "Something else is editing the project. Nothing was made." }

// One text in six forms. Only the first word differs in names, so that a sample can be told from another.
def FORMS = [
    [1, "no HTML",                       { "R&D it's" }],
    [2, "begins with <html>",            { "<html><b>BOLD</b> <font color='red'>RED</font> R&amp;D</html>" }],
    [3, "tags, but no <html>",           { "<b>BOLD</b> <font color='red'>RED</font> R&amp;D" }],
    [4, "escaped, as the bridge does it", { "&lt;b&gt;BOLD&lt;/b&gt; R&amp;D it&#039;s" }],
    [5, "escaped, after <html>",         { "<html>&lt;b&gt;BOLD&lt;/b&gt; R&amp;D it&#039;s</html>" }],
    [6, "a link to the sample package",  { String id -> "<html><a href=\"mdel://" + id + "\">LINK</a> to the package</html>" }]
]
// The number stands after <html>, or the text would no longer begin with it.
def numbered = { String code, String text -> text.startsWith("<html>") ? "<html>" + code + " " + text.substring(6) : code + " " + text }

def inSession = { String title, Closure work ->
    sessions.createSession(project, title)
    boolean done = false
    try { def result = work(); done = true; return result }
    finally { if (done) { sessions.closeSession(project) } else { sessions.cancelSession(project) } }
}
def elements = ModelElementsManager.getInstance()
def removeOld = {
    def old = project.getPrimaryModel().getOwnedElement().findAll { it.eClass().getName() == "Package" && it.getName() == NAME }
    if (!old.isEmpty()) { inSession("Remove the HTML samples") { old.each { elements.removeElement(it) } } }
    return old.size()
}
def previous = UIManager.get(KEY)
if (previous instanceof java.awt.Window) { previous.dispose() }
UIManager.put(KEY, null)
removeOld()

// ---- the samples ---------------------------------------------------------------------------
def factory = project.getElementsFactory()
def requirement = StereotypesHelper.getStereotype(project, "Requirement", "SysML")
def rows = []                       // [code, where to look, what is stored, element to show, which form]
def diagram = null
inSession("Make the HTML samples") {
    def pkg = factory.createPackageInstance(); pkg.setName(NAME); elements.addElement(pkg, project.getPrimaryModel())
    def make = { String name -> def e = factory.createClassInstance(); e.setName(name); elements.addElement(e, pkg); return e }
    diagram = elements.createDiagram(requirement == null ? "Class Diagram" : "Requirement Diagram", pkg)
    diagram.setName("HTML samples")
    def sheet = project.getDiagram(diagram)
    // What to say about it: a sample that cannot be drawn must not take the others with it.
    def draw = { Object e, int column, int row, String about ->
        def shape = null
        try { shape = PresentationElementsManager.getInstance().createShapeElement(e, sheet, false, new Point(40 + 330 * column, 40 + 130 * row)) } catch (Throwable ignored) { }
        return shape == null ? about + " (not drawn)" : about
    }
    def later = []
    FORMS.each { form ->
        int n = form[0]; String text = n == 6 ? form[2].call(pkg.getID()) : form[2].call(); String about = form[1]
        if (n < 6) {
            String name = numbered("N" + n, text); def e = make(name)
            rows << ["N" + n + " tree", "Name in the containment tree", name, e, about]
            later << ["N" + n + " shape", "Name in the diagram, 1st column", name, e, draw(e, 0, n - 1, about)]
        }
        String documentation = numbered("D" + n, text); def documented = make("Documented " + n)
        CoreHelper.setComment(documented, documentation)
        later << ["D" + n, "Documentation pane, with \"Documented " + n + "\" selected", documentation, documented, about]
        String body = numbered("C" + n, text); def note = factory.createCommentInstance()
        note.setBody(body); elements.addElement(note, pkg)
        later << ["C" + n, "Note in the diagram, 2nd column", body, note, draw(note, 1, n - 1, about)]
        if (requirement != null) {
            String wanted = numbered("R" + n, text); def need = make("Requirement " + n)
            StereotypesHelper.addStereotype(need, requirement)
            StereotypesHelper.setStereotypePropertyValue(need, requirement, "Text", wanted)
            later << ["R" + n, "Requirement text in the diagram, 3rd column", wanted, need, draw(need, 2, n - 1, about)]
        }
    }
    rows.addAll(later)
}
rows = rows.sort { a, b -> a[1].replaceAll("\\d\"", "") <=> b[1].replaceAll("\\d\"", "") ?: a[0] <=> b[0] }

// ---- the questions -------------------------------------------------------------------------
def CHOICES = ["(not looked at)", "Formatted: bold, red or a link", "Plain: I see < > tags", "Plain: I see codes like &lt; or &amp;", "Something else, or both"] as String[]
def plain = { String text -> def label = new JLabel(); label.putClientProperty("html.disable", Boolean.TRUE); label.setText(text); return label }
def panel = new JPanel(new GridBagLayout())
def place = { Object component, int x, int y, double wide -> panel.add(component, new GridBagConstraints(x, y, 1, 1, wide, 0.0d, GridBagConstraints.WEST, GridBagConstraints.HORIZONTAL, new Insets(2, 5, 2, 5), 0, 0)) }
def answers = [:]
def heading = null
int line = 0
rows.each { row ->
    String group = row[1].replaceAll(", with \".*", "")
    if (group != heading) { heading = group; def title = plain(group); title.setFont(title.getFont().deriveFont(java.awt.Font.BOLD)); place(title, 0, line, 0.0d); panel.add(plain(""), new GridBagConstraints()); line++ }
    def show = new JButton(row[0])
    def element = row[3]
    show.addActionListener({ event -> try { application.getMainFrame().getBrowser().getContainmentTree().openNode(element, true) } catch (Exception e) { application.getGUILog().log("HTML samples: " + e.getClass().getSimpleName()) } } as java.awt.event.ActionListener)
    def box = new JComboBox(CHOICES)
    answers[row[0]] = box
    place(show, 0, line, 0.0d); place(plain(row[4]), 1, line, 0.0d); place(box, 2, line, 0.0d)
    def stored = new JTextField(row[2], 36); stored.setEditable(false); stored.setCaretPosition(0); place(stored, 3, line, 1.0d)
    line++
}
def remarks = new JTextField(40)
def report = {
    def lines = ["HTML samples, " + (requirement == null ? "UML" : "SysML") + " project, Java " + System.getProperty("java.version")]
    answers.each { code, box -> lines << code + ": " + box.getSelectedItem() }
    lines << "Remarks: " + remarks.getText()
    return lines.join("\n")
}
def whole = new JPanel(new BorderLayout(6, 6))
def intro = new JPanel(); intro.setLayout(new BoxLayout(intro, BoxLayout.Y_AXIS))
["Look at each sample in Cameo and pick what you see. The button selects the sample in the containment tree; the right column is what is stored.",
 "Also worth a remark: the tooltip over N1 to N5 in the tree, and whether D6, C6 and R6 open something when you click LINK."].each { intro.add(plain(it)) }
def copy = new JButton("Copy answers"); def remove = new JButton("Remove samples")
def bottom = new JPanel(); [plain("Remarks:"), remarks, copy, remove].each { bottom.add(it) }
def scroll = new JScrollPane(panel); scroll.getVerticalScrollBar().setUnitIncrement(16)
whole.add(intro, BorderLayout.NORTH); whole.add(scroll, BorderLayout.CENTER); whole.add(bottom, BorderLayout.SOUTH)
if (java.awt.GraphicsEnvironment.isHeadless()) { return [whole, report, removeOld, rows] }          // only the authors' own trial

project.getDiagram(diagram).open()
def window = new JDialog(application.getMainFrame(), "HTML samples: what do you see?", false)
window.setDefaultCloseOperation(WindowConstants.DISPOSE_ON_CLOSE)
copy.addActionListener({ event -> java.awt.Toolkit.getDefaultToolkit().getSystemClipboard().setContents(new StringSelection(report()), null); copy.setText("Copied") } as java.awt.event.ActionListener)
remove.addActionListener({ event ->
    try {
        if (application.getProject() == null || !application.getProject().is(project) || sessions.isSessionCreated(project)) { remove.setText("Not now: another project or edit is open"); return }
        removeOld(); remove.setText("Removed"); remove.setEnabled(false)
    } catch (Exception e) { remove.setText("Failed: " + e.getClass().getSimpleName()) }
} as java.awt.event.ActionListener)
window.setContentPane(whole); window.setSize(1050, 720); window.setLocationRelativeTo(application.getMainFrame())
UIManager.put(KEY, window)
window.setVisible(true)
return "Made " + NAME + " with " + rows.size() + " samples. Nothing is saved."
