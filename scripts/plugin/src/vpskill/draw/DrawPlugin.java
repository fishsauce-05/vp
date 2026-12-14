package vpskill.draw;

import java.awt.Color;
import java.awt.Point;
import java.io.File;
import java.io.PrintWriter;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

import com.vp.plugin.ApplicationManager;
import com.vp.plugin.DiagramManager;
import com.vp.plugin.ProjectManager;
import com.vp.plugin.VPPlugin;
import com.vp.plugin.VPPluginCommandLineSupport;
import com.vp.plugin.VPPluginInfo;
import com.vp.plugin.diagram.IDiagramElement;
import com.vp.plugin.diagram.IDiagramTypeConstants;
import com.vp.plugin.diagram.IDiagramUIModel;
import com.vp.plugin.diagram.IShapeUIModel;
import com.vp.plugin.diagram.IShapeTypeConstants;
import com.vp.plugin.diagram.shape.IActivityPartitionHeaderUIModel;
import com.vp.plugin.diagram.shape.IActivitySwimlane2CompartmentUIModel;
import com.vp.plugin.diagram.shape.IActivitySwimlane2NewUIModel;
import com.vp.plugin.diagram.shape.IUseCaseUIModel;
import com.vp.plugin.model.IAssociation;
import com.vp.plugin.model.IAssociationEnd;
import com.vp.plugin.model.IAttribute;
import com.vp.plugin.model.IClass;
import com.vp.plugin.model.IControlFlow;
import com.vp.plugin.model.IDBColumn;
import com.vp.plugin.model.IDBForeignKey;
import com.vp.plugin.model.IDBTable;
import com.vp.plugin.model.IActivation;
import com.vp.plugin.model.IActivityPartition;
import com.vp.plugin.model.IActivitySwimlane2;
import com.vp.plugin.model.IInteractionLifeLine;
import com.vp.plugin.model.IMessage;
import com.vp.plugin.model.IModelElement;
import com.vp.plugin.model.IOperation;
import com.vp.plugin.model.IParameter;
import com.vp.plugin.model.IProject;
import com.vp.plugin.model.IRelationship;
import com.vp.plugin.model.factory.IModelElementFactory;

/**
 * Draws one diagram from a text description (see references/diagram-format.md) and saves the project.
 *
 * DIAGRAM|type|name|layout
 * N|id|kind|label|x|y|w|h|body|parent
 * E|kind|from|to|label|fromMult|toMult|fromRole|toRole|points
 */
public class DrawPlugin implements VPPlugin, VPPluginCommandLineSupport {
    private static final Color BLUE = new Color(122, 203, 245);
    private static final int SEQUENCE_TOP = 90;
    private static final int SEQUENCE_STEP = 42;

    private final IModelElementFactory factory = IModelElementFactory.instance();
    private final Map<String, IModelElement> models = new HashMap<>();
    private final Map<String, IShapeUIModel> shapes = new HashMap<>();
    private DiagramManager diagrams;
    private int lifelineHeight;
    private PrintWriter log;
    // per message: the activation bar each end attaches to (null for an actor) and the call it returns from
    private final List<IShapeUIModel[]> messageEnds = new ArrayList<>();
    private final List<IActivation[]> messageActivations = new ArrayList<>();
    private final List<Integer> returnsTo = new ArrayList<>();
    private final List<IMessage> createdMessages = new ArrayList<>();
    private IDiagramUIModel diagram;
    private Map<String, Integer> typeCodes;
    private final List<String> unknownTypes = new ArrayList<>();
    private final Map<IDBTable, List<String[]>> pendingForeignKeys = new HashMap<>();
    // activity swimlanes: one swimlane shape whose vertical partitions are the lanes, left to right
    private final Map<String, IActivityPartition> lanes = new HashMap<>();
    private IShapeUIModel swimlaneShape;
    private final Map<String, IShapeUIModel> laneCells = new HashMap<>();
    private static final int LANE_HEADER = 30;

    public void loaded(VPPluginInfo info) { }

    public void unloaded() { }

    public void invoke(String[] args) {
        try (PrintWriter log = new PrintWriter(new File(args[2]), "UTF-8")) {
            try {
                draw(new File(args[0]), new File(args[1]), log);
                log.println("DONE");
            } catch (Throwable t) {
                t.printStackTrace(log);
            }
        } catch (Exception e) {
            throw new RuntimeException(e);
        }
    }

    private static String diagramType(String type) {
        switch (type) {
            case "class": case "layer": return IDiagramTypeConstants.DIAGRAM_TYPE_CLASS_DIAGRAM;
            case "usecase": return IDiagramTypeConstants.DIAGRAM_TYPE_USE_CASE_DIAGRAM;
            case "activity": return IDiagramTypeConstants.DIAGRAM_TYPE_ACTIVITY_DIAGRAM;
            case "dfd": return IDiagramTypeConstants.DIAGRAM_TYPE_DATA_FLOW_DIAGRAM;
            case "sequence": return IDiagramTypeConstants.DIAGRAM_TYPE_INTERACTION_DIAGRAM;
            case "erd": return IDiagramTypeConstants.DIAGRAM_TYPE_ER_DIAGRAM;
            default: throw new IllegalArgumentException("Unknown diagram type " + type);
        }
    }

    private void draw(File spec, File out, PrintWriter log) throws Exception {
        this.log = log;
        ProjectManager projects = ApplicationManager.instance().getProjectManager();
        diagrams = ApplicationManager.instance().getDiagramManager();
        List<String> lines = new ArrayList<>();
        for (String line : Files.readAllLines(spec.toPath(), StandardCharsets.UTF_8)) {
            if (!line.trim().isEmpty() && !line.startsWith("#")) lines.add(line);
        }
        String[] head = lines.get(0).split("\\|", -1);
        if (!head[0].equals("DIAGRAM")) throw new IllegalArgumentException("The first line must be DIAGRAM|type|name|layout");

        // VP can only start from an existing project, so the template it opened is emptied first
        IProject project = projects.getProject();
        for (IDiagramUIModel old : project.toDiagramArray()) old.delete();
        for (IModelElement old : project.toModelElementArray()) {
            try {
                old.delete();
            } catch (UnsupportedOperationException keptByVisualParadigm) {
                // the project format element cannot be deleted
            }
        }
        project.setName(head[2]);
        diagram = diagrams.createDiagram(diagramType(head[1]));
        diagram.setName(head[2]);

        boolean needLayout = false;
        int nodes = 0;
        int messages = 0;
        for (String line : lines) {
            if (line.startsWith("E|message|")) messages++;
        }
        lifelineHeight = SEQUENCE_TOP + SEQUENCE_STEP * messages + 10;
        int lifelineIndex = 0;
        lanes(lines);
        for (String line : lines) {
            String[] f = line.split("\\|", -1);
            // lanes are drawn by lanes(); marks and highlights annotate the report's figures only
            if (!f[0].equals("N") || f[2].equals("lane") || f[2].equals("mark") || f[2].equals("highlight")) continue;
            boolean inSequence = f[2].equals("lifeline") || f[2].equals("seqactor");
            if (inSequence && f[4].isEmpty()) {
                f[4] = String.valueOf(70 + 210 * lifelineIndex);
                f[5] = "30";
            }
            if (inSequence) lifelineIndex++;
            needLayout |= f[4].isEmpty();
            node(f);
            nodes++;
        }
        for (String line : lines) {
            String[] f = line.split("\\|", -1);
            if (!f[0].equals("N") || f.length < 10 || f[9].isEmpty()) continue;
            if (lanes.containsKey(f[9])) {
                lanes.get(f[9]).addContainedElement(models.get(f[1]));
                laneCells.get(f[9]).addChild(shapes.get(f[1]));
                continue;
            }
            if (!shapes.containsKey(f[9])) throw new IllegalArgumentException("Unknown parent, check the | count: " + line);
            shapes.get(f[9]).addChild(shapes.get(f[1]));
        }
        if (head[1].equals("sequence")) activations(lines);
        int edges = 0;
        int messageIndex = 0;
        for (String line : lines) {
            String[] f = line.split("\\|", -1);
            if (!f[0].equals("E")) continue;
            if (f.length > 10) throw new IllegalArgumentException("Too many | in edge, the route is lost: " + line);
            Point[] route = points(f.length > 9 ? f[9] : "");
            if (f[1].equals("message") && head[1].equals("sequence")) {
                if (route == null) route = messageRoute(f[2], f[3], SEQUENCE_TOP + SEQUENCE_STEP * messageIndex);
                message(f, route, messageIndex);
                messageIndex++;
                edges++;
                continue;
            }
            edge(f, route);
            edges++;
        }
        for (Map.Entry<IDBTable, List<String[]>> left : pendingForeignKeys.entrySet()) {
            for (String[] c : left.getValue()) addColumn(left.getKey(), c);       // no edge was drawn for it
        }
        for (IShapeUIModel shape : shapes.values()) {
            if (shape.getMetaModelElement() instanceof IDBTable) {
                int x = shape.getX(), y = shape.getY();
                shape.fitSize();
                shape.setBounds(x, y, shape.getWidth(), shape.getHeight());
            }
        }
        if (head[1].equals("sequence")) {
            // VP shortens a lifeline to its last activation, the whole diagram reads better with equal lengths
            for (IShapeUIModel shape : shapes.values()) {
                IModelElement m = shape.getMetaModelElement();
                if (m instanceof IInteractionLifeLine) shape.setBounds(shape.getX(), shape.getY(), shape.getWidth(), lifelineHeight);
            }
        }
        if (!unknownTypes.isEmpty()) log.println("column types unknown to VP, left as default: " + unknownTypes);
        if (!head[1].equals("sequence")) {
            // right-angled connectors, as in the sample essays; the routes of the description keep their points
            diagram.setConnectorStyle(com.vp.plugin.diagram.IConnectorUIModel.CS_RECTI_LINEAR);
            for (com.vp.plugin.diagram.IConnectorUIModel c : diagram.toConnectorUIModelArray()) {
                c.setConnectorStyle(com.vp.plugin.diagram.IConnectorUIModel.CS_RECTI_LINEAR);
            }
        }
        if (head.length > 3 && head[3].equals("route")) {
            // VP's orthogonal router: shapes stay where the description put them, every line is routed again
            try {
                diagrams.layout(diagram, DiagramManager.LAYOUT_ROUTE_CONNECTORS_ORTHOGONAL);
            } catch (Throwable t) {
                log.println("orthogonal routing failed: " + t);
            }
        }
        if (needLayout) {
            int kind = head.length > 3 && head[3].equals("hierarchic") ? DiagramManager.LAYOUT_HIERARCHIC
                    : DiagramManager.LAYOUT_ORTHOGONAL;
            try {
                diagrams.layout(diagram, kind);
            } catch (Throwable t) {
                log.println("layout failed: " + t);
            }
        }
        log.println("nodes " + nodes + " edges " + edges);
        out.getParentFile().mkdirs();
        log.println("saved " + projects.saveProjectAs(out));
    }

    /** N|id|lane|name|x|y|w|h: lanes are side by side, so together they give the swimlane's bounds. */
    private void lanes(List<String> lines) {
        List<String[]> found = new ArrayList<>();
        for (String line : lines) {
            String[] f = line.split("\\|", -1);
            if (f[0].equals("N") && f[2].equals("lane")) found.add(f);
        }
        if (found.isEmpty()) return;
        IActivitySwimlane2 swimlane = factory.createActivitySwimlane2();
        swimlane.setName("");
        int x1 = Integer.MAX_VALUE, y1 = Integer.MAX_VALUE, x2 = 0, y2 = 0;
        for (String[] f : found) {
            IActivityPartition partition = factory.createActivityPartition();
            partition.setName(f[3]);
            swimlane.addVerticalPartition(partition);
            lanes.put(f[1], partition);
            int x = Integer.parseInt(f[4]), y = Integer.parseInt(f[5]);
            x1 = Math.min(x1, x);
            y1 = Math.min(y1, y);
            x2 = Math.max(x2, x + Integer.parseInt(f[6]));
            y2 = Math.max(y2, y + Integer.parseInt(f[7]));
        }
        swimlaneShape = (IShapeUIModel) diagrams.createDiagramElement(diagram, swimlane);
        swimlaneShape.setBounds(x1, y1, x2 - x1, y2 - y1);
        // VP's swimlane is a grid: a header per partition, and a compartment under it that holds the shapes
        IActivitySwimlane2NewUIModel grid = (IActivitySwimlane2NewUIModel) swimlaneShape;
        List<String> partitionIds = new ArrayList<>(), compartmentIds = new ArrayList<>();
        for (String[] f : found) {
            IActivityPartition partition = lanes.get(f[1]);
            int x = Integer.parseInt(f[4]), y = Integer.parseInt(f[5]), w = Integer.parseInt(f[6]), h = Integer.parseInt(f[7]);
            IActivityPartitionHeaderUIModel header = (IActivityPartitionHeaderUIModel) diagrams.createDiagramElement(diagram, partition);
            header.setSwimlane(grid);
            header.setHorizontal(false);
            header.setBounds(x, y, w, LANE_HEADER);
            header.setRequestResetCaption(true);
            swimlaneShape.addChild(header);
            // the grid refers to its columns by the id of their header shape, not of the partition model:
            // with model ids VP cannot match a column to its compartment and adds a "Partition2" of its own
            partitionIds.add(header.getId());
            IActivitySwimlane2CompartmentUIModel cell = (IActivitySwimlane2CompartmentUIModel)
                    diagrams.createDiagramElement(diagram, IShapeTypeConstants.SHAPE_TYPE_ACTIVITY_SWIMLANE2_COMPARTMENT);
            cell.setVerticalPartitionId(header.getId());
            cell.setBounds(x, y + LANE_HEADER, w, h - LANE_HEADER);
            swimlaneShape.addChild(cell);
            compartmentIds.add(cell.getId());
            laneCells.put(f[1], cell);
        }
        grid.setVerticalPartitionIds(partitionIds.toArray(new String[0]));
        grid.setCompartmentIds(compartmentIds.toArray(new String[0]));
    }

    private Point[] messageRoute(String from, String to, int y) {
        int x1 = shapes.get(from).getX() + shapes.get(from).getWidth() / 2;
        int x2 = shapes.get(to).getX() + shapes.get(to).getWidth() / 2;
        int half = ACTIVATION_WIDTH / 2;
        if (from.equals(to)) {
            return new Point[] {new Point(x1 + half, y), new Point(x1 + 40, y), new Point(x1 + 40, y + 16), new Point(x1 + half, y + 16)};
        }
        // the arrow starts and stops at the edge of the activation bar, not at the dashed line
        int side = x2 > x1 ? half : -half;
        return new Point[] {new Point(x1 + side, y), new Point(x2 - side, y)};
    }

    private static final int ACTIVATION_WIDTH = 14;

    /** One execution occurrence on a lifeline, from the message that starts it to the last one it takes part in. */
    private static final class Frame {
        final String id;
        final int start;
        int last;
        int end = -1;
        int caller = -1;      // the message that opened it
        Frame(String id, int start) { this.id = id; this.start = start; this.last = start; }
    }

    /**
     * Works out the activation bars from the order of the messages, as a call stack: a message to a
     * lifeline already on the stack is a return to it, any other message opens a new bar on the target,
     * and a bar that gets no explicit return ends when its caller sends the next message.
     */
    private void activations(List<String> lines) {
        List<String[]> msgs = new ArrayList<>();
        for (String line : lines) {
            String[] f = line.split("\\|", -1);
            if (f[0].equals("E") && f[1].equals("message")) msgs.add(f);
        }
        List<Frame> stack = new ArrayList<>(), all = new ArrayList<>();
        Frame[][] ends = new Frame[msgs.size()][2];
        for (int i = 0; i < msgs.size(); i++) {
            String a = msgs.get(i)[2], b = msgs.get(i)[3];
            int at = indexOf(stack, a);
            if (at < 0) {
                Frame f = new Frame(a, i);
                stack.add(f);
                all.add(f);
                at = stack.size() - 1;
            }
            while (stack.size() - 1 > at) close(stack, stack.get(stack.size() - 1).last);
            Frame from = stack.get(at);
            from.last = i;
            Frame to;
            int ret = -1;
            if (b.equals(a)) {
                to = from;
            } else if (indexOf(stack, b) >= 0) {
                int target = indexOf(stack, b);
                while (stack.size() - 1 > target) {
                    Frame closing = stack.get(stack.size() - 1);
                    if (stack.size() - 2 == target) ret = closing.caller;
                    close(stack, i);
                }
                to = stack.get(target);
                to.last = i;
            } else {
                to = new Frame(b, i);
                to.caller = i;
                stack.add(to);
                all.add(to);
            }
            ends[i][0] = from;
            ends[i][1] = to;
            returnsTo.add(ret);
        }
        while (!stack.isEmpty()) close(stack, stack.get(stack.size() - 1).last + 1);

        Map<Frame, IActivation> acts = new HashMap<>();
        Map<Frame, IShapeUIModel> bars = new HashMap<>();
        for (Frame f : all) {
            IModelElement owner = models.get(f.id);
            if (!(owner instanceof IInteractionLifeLine)) continue;       // an actor has no activation in VP
            IActivation act = factory.createActivation();
            ((IInteractionLifeLine) owner).addActivation(act);
            IShapeUIModel line = shapes.get(f.id);
            IShapeUIModel bar = (IShapeUIModel) diagrams.createDiagramElement(diagram, act);
            int top = SEQUENCE_TOP + SEQUENCE_STEP * f.start - 6;
            int bottom = Math.max(SEQUENCE_TOP + SEQUENCE_STEP * f.end + 10, top + 24);
            line.addChild(bar);
            // VP moves a new child to the parent's left edge, so the place is set once it belongs to the lifeline
            bar.setBounds(line.getX() + line.getWidth() / 2 - ACTIVATION_WIDTH / 2, top, ACTIVATION_WIDTH, bottom - top);
            acts.put(f, act);
            bars.put(f, bar);
        }
        for (Frame[] e : ends) {
            messageEnds.add(new IShapeUIModel[] {bars.get(e[0]), bars.get(e[1])});
            messageActivations.add(new IActivation[] {acts.get(e[0]), acts.get(e[1])});
        }
    }

    private static int indexOf(List<Frame> stack, String id) {
        for (int i = stack.size() - 1; i >= 0; i--) if (stack.get(i).id.equals(id)) return i;
        return -1;
    }

    private static void close(List<Frame> stack, int end) {
        Frame f = stack.remove(stack.size() - 1);
        f.end = Math.max(end, f.last);
    }

    private void message(String[] f, Point[] route, int index) {
        IMessage message = factory.createMessage();
        if (f.length > 4 && !f[4].isEmpty()) message.setName(f[4]);
        IShapeUIModel from = shapes.get(f[2]), to = shapes.get(f[3]);
        if (from == null || to == null) throw new IllegalArgumentException("Unknown node in message: " + String.join("|", f));
        message.setFrom(models.get(f[2]));
        message.setTo(models.get(f[3]));
        if (index < messageEnds.size()) {
            IActivation[] acts = messageActivations.get(index);
            IShapeUIModel[] bars = messageEnds.get(index);
            if (acts[0] != null) message.setFromActivation(acts[0]);
            if (acts[1] != null) message.setToActivation(acts[1]);
            if (bars[0] != null) from = bars[0];
            if (bars[1] != null) to = bars[1];
            int caller = returnsTo.get(index);
            if (caller >= 0 && caller < createdMessages.size()) createdMessages.get(caller).setReturnMessage(message);
        }
        if (f[2].equals(f[3])) message.setType(IMessage.TYPE_SELF_MESSAGE);
        IDiagramElement connector = diagrams.createConnector(diagram, message, from, to, route);
        if (connector == null) throw new IllegalStateException("VP refused the message: " + String.join("|", f));
        connector.setRequestResetCaption(true);
        createdMessages.add(message);
    }

    private static Point[] points(String text) {
        if (text == null || text.trim().isEmpty()) return null;
        String[] parts = text.trim().split(" ");
        Point[] result = new Point[parts.length];
        for (int i = 0; i < parts.length; i++) {
            String[] xy = parts[i].split(",");
            result[i] = new Point(Integer.parseInt(xy[0]), Integer.parseInt(xy[1]));
        }
        return result;
    }

    private IModelElement createModel(String kind) {
        switch (kind) {
            case "class": case "abstract": case "interface": case "enum": case "persistable": return factory.createClass();
            case "actor": return factory.createActor();
            case "usecase": return factory.createUseCase();
            case "system": return factory.createSystem();
            case "package": return factory.createPackage();
            case "initial": return factory.createInitialNode();
            case "final": return factory.createActivityFinalNode();
            case "action": return factory.createActivityAction();
            case "decision": return factory.createDecisionNode();
            case "merge": return factory.createMergeNode();
            case "fork": return factory.createForkNode();
            case "join": return factory.createJoinNode();
            case "lifeline": return factory.createInteractionLifeLine();
            case "seqactor": return factory.createInteractionActor();
            case "table": return factory.createDBTable();
            case "external": return factory.createDFExternalEntity();
            case "process": return factory.createDFProcess();
            case "store": return factory.createDFDataStore();
            default: throw new IllegalArgumentException("Unknown node kind " + kind);
        }
    }

    private void node(String[] f) {
        String id = f[1], kind = f[2], label = f[3];
        IModelElement model = createModel(kind);
        model.setName(label);        // an empty name hides VP's default such as "DecisionNode"
        String body = f.length > 8 ? f[8] : "";
        if (model instanceof IClass) fillClass((IClass) model, kind, body);
        if (model instanceof IDBTable) fillTable((IDBTable) model, body);
        IShapeUIModel shape = (IShapeUIModel) diagrams.createDiagramElement(diagram, model);
        if (!f[4].isEmpty()) {
            int x = Integer.parseInt(f[4]), y = Integer.parseInt(f[5]);
            if (f[6].isEmpty()) {
                shape.setBounds(x, y, shape.getWidth(), shape.getHeight());
                shape.fitSize();
            } else {
                shape.setBounds(x, y, Integer.parseInt(f[6]), Integer.parseInt(f[7]));
            }
        } else {
            shape.fitSize();
        }
        if (kind.equals("lifeline")) {
            // headless VP reports width 0 until it paints, so the width is set from the name
            int width = f[6].isEmpty() ? Math.max(80, label.length() * 7 + 24) : Integer.parseInt(f[6]);
            shape.setBounds(shape.getX(), shape.getY(), width, lifelineHeight);
            shape.setRequestFitSize(false);     // keep that width, the activation bars are centred on it
        } else if (kind.equals("seqactor")) {
            shape.setBounds(shape.getX(), shape.getY(), shape.getWidth(), lifelineHeight);
        }
        if (kind.equals("system")) {
            shape.getFillColor().setColor1(Color.WHITE, true);
        } else if (kind.equals("package")) {
            shape.getFillColor().setColor1(new Color(226, 240, 250), true);
        } else if (!kind.equals("initial") && !kind.equals("final")
                && !kind.equals("fork") && !kind.equals("join") && !kind.equals("actor") && !kind.equals("seqactor")) {
            shape.setBackground(BLUE);
        }
        if (shape instanceof IUseCaseUIModel) ((IUseCaseUIModel) shape).setShowExtensionPoint(false);
        shape.setRequestResetCaption(true);
        models.put(id, model);
        shapes.put(id, shape);
    }

    /** body: attr:type;attr:type//op(a:int,b:str):ret;op()  A leading - or + sets the visibility. */
    private void fillClass(IClass c, String kind, String body) {
        c.setAbstract(kind.equals("abstract"));
        if (kind.equals("interface")) c.addStereotype("Interface");
        if (kind.equals("enum")) c.addStereotype("enumeration");
        if (kind.equals("persistable")) c.addStereotype("ORM Persistable");
        String[] parts = body.split("//", -1);
        if (!parts[0].isEmpty()) {
            for (String text : parts[0].split(";")) {
                String[] v = visibility(text.trim());
                String[] nt = v[1].split(":", 2);
                IAttribute a = c.createAttribute();
                a.setName(nt[0].trim());
                a.setVisibility(v[0]);
                if (nt.length > 1) a.setType(nt[1].trim());
            }
        }
        if (parts.length > 1 && !parts[1].isEmpty()) {
            for (String text : parts[1].split(";")) {
                String[] v = visibility(text.trim());
                int open = v[1].indexOf('('), close = v[1].lastIndexOf(')');
                IOperation op = c.createOperation();
                op.setName(v[1].substring(0, open).trim());
                op.setVisibility(v[0]);
                String params = v[1].substring(open + 1, close).trim();
                if (!params.isEmpty()) {
                    for (String p : params.split(",")) {
                        String[] nt = p.split(":", 2);
                        IParameter parameter = op.createParameter();
                        parameter.setName(nt[0].trim());
                        if (nt.length > 1) parameter.setType(nt[1].trim());
                    }
                }
                String rest = v[1].substring(close + 1).trim();
                if (rest.startsWith(":")) op.setReturnType(rest.substring(1).trim());
            }
        }
    }

    private static String[] visibility(String text) {
        if (text.startsWith("-")) return new String[] {IAttribute.VISIBILITY_PRIVATE, text.substring(1)};
        if (text.startsWith("+")) return new String[] {IAttribute.VISIBILITY_PUBLIC, text.substring(1)};
        if (text.startsWith("#")) return new String[] {IAttribute.VISIBILITY_PROTECTED, text.substring(1)};
        return new String[] {IAttribute.VISIBILITY_UNSPECIFIED, text};
    }

    /** body: column:type:PK;column:type:FK;column:type:U;column:type */
    private void fillTable(IDBTable table, String body) {
        if (body.isEmpty()) return;
        for (String text : body.split(";")) {
            String[] c = text.trim().split(":", -1);
            if (c.length > 2 && c[2].contains("FK")) {
                pendingForeignKeys.computeIfAbsent(table, t -> new ArrayList<>()).add(c);
            } else {
                addColumn(table, c);
            }
        }
    }

    /** Learn VP's numeric type codes once, by asking it how each code reads. */
    private static Map<String, Integer> columnTypes(IDBColumn probe) {
        Map<String, Integer> codes = new HashMap<>();
        for (int code = 0; code < 300; code++) {
            try {
                probe.setType(code);
                String text = probe.getTypeInText();
                if (text == null || text.isEmpty()) continue;
                String name = text.replaceAll("[(].*", "").trim().toLowerCase();
                if (!name.isEmpty()) codes.putIfAbsent(name, code);
            } catch (RuntimeException notAType) {
                // this code is not a type
            }
        }
        return codes;
    }

    /** varchar(255) becomes the varchar type with length 255. */
    private void setColumnType(IDBColumn column, String type) {
        if (typeCodes == null) typeCodes = columnTypes(column);
        int open = type.indexOf('(');
        String name = (open < 0 ? type : type.substring(0, open)).trim().toLowerCase();
        Integer code = typeCodes.get(name);
        if (code != null) column.setType(code);
        else unknownTypes.add(name);
        if (open >= 0) {
            String size = type.substring(open + 1, type.length() - 1).split(",")[0].trim();
            column.setLength(Integer.parseInt(size));
        } else {
            column.setLength(0);
        }
    }

    private void addColumn(IDBTable table, String[] c) {
        String flags = c.length > 2 ? c[2] : "";
        IDBColumn column = table.createDBColumn();
        column.setName(c[0]);
        if (c.length > 1) setColumnType(column, c[1]);
        column.setPrimaryKey(flags.contains("PK"));
        column.setUnique(flags.contains("U"));
        column.setNullable(flags.contains("N"));
    }

    /** VP adds the foreign key column itself when two tables are joined, so it takes the designed name. */
    private void nameForeignKey(IDBTable child, IDBTable parent, int before, String wanted) {
        IDBColumn[] now = child.toDBColumnArray();
        List<String[]> waiting = pendingForeignKeys.get(child);
        if (now.length != before + 1 || waiting == null) return;
        String parentKey = "";
        for (IDBColumn c : parent.toDBColumnArray()) {
            if (c.isPrimaryKey()) parentKey = c.getName();
        }
        String[] chosen = null;
        for (String[] c : waiting) {
            if (c[0].equals(wanted)) chosen = c;
        }
        for (String[] c : waiting) {
            if (chosen == null && c[0].equalsIgnoreCase(parentKey)) chosen = c;
        }
        if (chosen == null && !waiting.isEmpty()) chosen = waiting.get(0);
        if (chosen == null) return;
        IDBColumn added = now[now.length - 1];
        added.setName(chosen[0]);
        String flags = chosen.length > 2 ? chosen[2] : "";
        added.setPrimaryKey(flags.contains("PK"));
        added.setUnique(flags.contains("U"));
        added.setNullable(flags.contains("N"));
        waiting.remove(chosen);
    }

    private void edge(String[] f, Point[] route) {
        String kind = f[1];
        if (kind.equals("extend")) {
            // VP draws the extend arrow at the "from" end, so the extended (base) use case goes first
            f = f.clone();
            String t = f[2];
            f[2] = f[3];
            f[3] = t;
            if (route != null) {
                Point[] r = new Point[route.length];
                for (int i = 0; i < route.length; i++) r[i] = route[route.length - 1 - i];
                route = r;
            }
        }
        IShapeUIModel from = shapes.get(f[2]), to = shapes.get(f[3]);
        if (from == null || to == null) throw new IllegalArgumentException("Unknown node in edge: " + String.join("|", f));
        IModelElement a = models.get(f[2]), b = models.get(f[3]);
        String label = f.length > 4 ? f[4] : "";
        IRelationship relation = relationship(kind, label);
        // VP adds the foreign key column as soon as both ends of the relation are set
        int columnsBefore = b instanceof IDBTable ? ((IDBTable) b).toDBColumnArray().length : 0;
        relation.setFrom(a);
        relation.setTo(b);
        if (relation instanceof IAssociation) {
            IAssociationEnd fromEnd = (IAssociationEnd) ((IAssociation) relation).getFromEnd();
            IAssociationEnd toEnd = (IAssociationEnd) ((IAssociation) relation).getToEnd();
            if (f.length > 5 && !f[5].isEmpty()) fromEnd.setMultiplicity(f[5]);
            if (f.length > 6 && !f[6].isEmpty()) toEnd.setMultiplicity(f[6]);
            if (f.length > 7 && !f[7].isEmpty()) fromEnd.setName(f[7]);
            if (f.length > 8 && !f[8].isEmpty()) toEnd.setName(f[8]);
            if (kind.equals("composition")) fromEnd.setAggregationKind(IAssociationEnd.AGGREGATION_KIND_COMPOSITED);
            if (kind.equals("aggregation")) fromEnd.setAggregationKind(IAssociationEnd.AGGREGATION_KIND_SHARED);
        }
        if (relation instanceof IDBForeignKey) {
            if (f.length > 5 && !f[5].isEmpty()) ((IDBForeignKey) relation).setFromMultiplicity(f[5]);
            if (f.length > 6 && !f[6].isEmpty()) ((IDBForeignKey) relation).setToMultiplicity(f[6]);
        }
        IDiagramElement connector = diagrams.createConnector(diagram, relation, from, to, route);
        if (connector == null) throw new IllegalStateException("VP refused the connector: " + String.join("|", f));
        if (relation instanceof IDBForeignKey) nameForeignKey((IDBTable) b, (IDBTable) a, columnsBefore, label);
        connector.setRequestResetCaption(true);
    }

    private IRelationship relationship(String kind, String label) {
        IRelationship r;
        switch (kind) {
            // in VP a generalization runs from the general class to the specific one
            case "generalization": return named(factory.createGeneralization(), label);
            case "realization": return named(factory.createRealization(), label);
            case "association": case "composition": case "aggregation": return named(factory.createAssociation(), label);
            case "dependency":
                r = factory.createDependency();
                if (label.equals("use")) {
                    r.addStereotype("use");
                    return r;
                }
                return named(r, label);
            case "include": return factory.createInclude();
            case "extend": return factory.createExtend();
            case "control":
                IControlFlow flow = factory.createControlFlow();
                if (!label.isEmpty()) flow.setGuard(label);
                return flow;
            case "dataflow": return named(factory.createDFDataFlow(), label);
            case "message":
                IMessage message = factory.createMessage();
                return named(message, label);
            case "fk": return factory.createDBForeignKey();     // the label names the column, see nameForeignKey
            default: throw new IllegalArgumentException("Unknown edge kind " + kind);
        }
    }

    private static IRelationship named(IRelationship r, String label) {
        if (!label.isEmpty()) r.setName(label);
        return r;
    }
}
