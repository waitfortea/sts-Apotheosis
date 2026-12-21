package selfsts.bridge;

import basemod.BaseMod;
import basemod.interfaces.RenderSubscriber;
import com.badlogic.gdx.graphics.Color;
import com.badlogic.gdx.graphics.Texture;
import com.badlogic.gdx.graphics.g2d.SpriteBatch;
import com.google.gson.JsonArray;
import com.google.gson.JsonElement;
import com.google.gson.JsonObject;
import com.google.gson.JsonParser;
import com.megacrit.cardcrawl.core.CardCrawlGame;
import com.megacrit.cardcrawl.core.Settings;
import com.megacrit.cardcrawl.dungeons.AbstractDungeon;
import com.megacrit.cardcrawl.dungeons.Exordium;
import com.megacrit.cardcrawl.dungeons.TheBeyond;
import com.megacrit.cardcrawl.dungeons.TheCity;
import com.megacrit.cardcrawl.helpers.ImageMaster;
import com.megacrit.cardcrawl.map.MapEdge;
import com.megacrit.cardcrawl.map.MapRoomNode;
import com.megacrit.cardcrawl.screens.DungeonMapScreen;
import java.lang.reflect.Field;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

/**
 * The selected history run's route drawn on the game's map (version 25): a
 * {@link RenderSubscriber} that reads a {@code .run} record from the JVM property
 * {@code selfsts.history.route} and marks, on the map screen of the current act, the map
 * nodes the human's run took with that seed.
 *
 * <p>The native run record stores the seed and the map-node symbols in {@code path_taken}
 * (one symbol per floor, and {@code BOSS} at each act's boss), but not the nodes' x
 * coordinates. The route is recovered by matching those symbols against the game's map:
 * {@link AbstractDungeon#map} has the generated act's nodes and {@link MapRoomNode#getEdges()}
 * its links. Where several nodes of the same symbol could have been taken, every matching
 * route is drawn; no information in the record distinguishes those nodes. The first three
 * acts' maps are handled; Act 4's special map is left alone.
 *
 * <p>Read-only: it reads the run record and the game's map, draws during the render hook, and
 * changes nothing in the game. Without the property nothing is subscribed. An older jar has
 * no such class and ignores the property.
 */
public final class HistoryRoute implements RenderSubscriber {
  public static final String PROPERTY = "selfsts.history.route";

  /** The map's height (15 rows): {@link AbstractDungeon#MAP_HEIGHT}. */
  private static final int MAP_ROWS = 15;
  /** The route's colour: a warm orange, with a dark under-stroke for contrast on the map. */
  private static final Color PATH = new Color(1.0F, 0.52F, 0.10F, 0.90F);
  private static final Color SHADE = new Color(0.10F, 0.05F, 0.0F, 0.55F);

  /** The normal-room symbols of each act, as the run's path_taken held them. */
  private static List<List<String>> acts;
  private static boolean subscribed;
  private static boolean broken;

  /** The map + act the cached route was built for, and the route itself. */
  private static Object mapSeen;
  private static int actSeen = -1;
  private static List<List<MapRoomNode>> route;
  private static List<MapRoomNode[]> edges;

  /**
   * Entry from the mod's initializer ({@link HudOverlay#initialize()}): load the record named
   * by the JVM property and subscribe; without the property, do nothing. A malformed record is
   * said once to the game's stderr and leaves the game alone.
   */
  public static void initialize() {
    if (subscribed || broken) {
      return;
    }
    String property = System.getProperty(PROPERTY);
    if (property == null || property.trim().isEmpty()) {
      return;
    }
    try {
      Path path = Paths.get(property.trim());
      acts = read(path);
      if (acts.isEmpty()) {
        throw new IllegalArgumentException("no path_taken room symbols");
      }
      BaseMod.subscribe(new HistoryRoute());
      subscribed = true;
      System.out.println("selfsts history route: " + path + " (" + acts.size() + " acts)");
    } catch (Throwable e) {
      broken = true;
      System.err.println("selfsts history route: " + property + " not read: " + e);
    }
  }

  /**
   * The run record's per-act route symbols: its {@code path_taken}, split at the boss markers
   * ({@code BOSS}, or {@code B}). Empty spans between the two bosses of A20's Act 3 are skipped
   * and boss markers are not part of a map's 15 normal rows.
   */
  private static List<List<String>> read(Path path) throws Exception {
    String text = new String(Files.readAllBytes(path), StandardCharsets.UTF_8);
    if (!text.isEmpty() && text.charAt(0) == '\uFEFF') {
      text = text.substring(1);
    }
    JsonObject root = new JsonParser().parse(text).getAsJsonObject();
    JsonElement taken = root.get("path_taken");
    if (taken == null || !taken.isJsonArray()) {
      throw new IllegalArgumentException("the record has no path_taken");
    }
    JsonArray symbols = taken.getAsJsonArray();
    List<List<String>> out = new ArrayList<>();
    List<String> current = new ArrayList<>();
    for (JsonElement element : symbols) {
      if (element == null || element.isJsonNull()) {
        continue;
      }
      String symbol = element.getAsString();
      if (symbol.equals("BOSS") || symbol.equals("B")) {
        if (!current.isEmpty()) {
          out.add(current);
          current = new ArrayList<>();
        }
      } else if (!symbol.isEmpty()) {
        current.add(symbol);
      }
    }
    if (!current.isEmpty()) {
      out.add(current);
    }
    return out;
  }

  @Override
  public void receiveRender(SpriteBatch sb) {
    if (broken) {
      return;
    }
    try {
      if (CardCrawlGame.mode != CardCrawlGame.GameMode.GAMEPLAY || CardCrawlGame.dungeon == null
          || AbstractDungeon.player == null || AbstractDungeon.screen != AbstractDungeon.CurrentScreen.MAP) {
        return;
      }
      int act = act();
      if (act < 0 || acts == null || act >= acts.size()) {
        return;
      }
      if (AbstractDungeon.map != mapSeen || act != actSeen) {
        mapSeen = AbstractDungeon.map;
        actSeen = act;
        rebuild(act);
      }
      if (route == null || edges == null || route.isEmpty()) {
        return;
      }
      draw(sb);
    } catch (Throwable e) {
      broken = true;
      System.err.println("selfsts history route: drawing off after " + e);
    }
  }

  /** The current normal act: Exordium (1), TheCity (2), TheBeyond (3); anything else is left alone. */
  private static int act() {
    if (CardCrawlGame.dungeon instanceof Exordium) {
      return 0;
    }
    if (CardCrawlGame.dungeon instanceof TheCity) {
      return 1;
    }
    if (CardCrawlGame.dungeon instanceof TheBeyond) {
      return 2;
    }
    return -1;
  }

  /**
   * Match the act's route symbols against the live map. The forward pass keeps every node
   * reachable with a matching symbol prefix; the backward pass drops nodes that cannot reach
   * the last recorded floor. The union drawn is therefore exactly the set of nodes and edges
   * on at least one route compatible with the record.
   */
  private static void rebuild(int act) {
    route = null;
    edges = null;
    if (AbstractDungeon.map == null) {
      return;
    }
    List<String> symbols = acts.get(act);
    if (symbols == null || symbols.isEmpty()) {
      return;
    }
    int length = Math.min(symbols.size(), MAP_ROWS);
    HashMap<Long, MapRoomNode> nodes = new HashMap<>();
    List<List<MapRoomNode>> rows = new ArrayList<>();
    for (int i = 0; i < MAP_ROWS; i++) {
      rows.add(new ArrayList<>());
    }
    for (Object rowObject : AbstractDungeon.map) {
      if (!(rowObject instanceof ArrayList)) {
        continue;
      }
      for (Object nodeObject : (ArrayList<?>) rowObject) {
        if (!(nodeObject instanceof MapRoomNode)) {
          continue;
        }
        MapRoomNode node = (MapRoomNode) nodeObject;
        if (node.x < 0 || node.y < 0 || node.y >= MAP_ROWS) {
          continue;
        }
        nodes.put(key(node.x, node.y), node);
        rows.get(node.y).add(node);
      }
    }
    List<Set<MapRoomNode>> forward = new ArrayList<>();
    Set<MapRoomNode> current = new HashSet<>();
    for (MapRoomNode node : rows.get(0)) {
      if (matches(node, symbols.get(0))) {
        current.add(node);
      }
    }
    forward.add(current);
    for (int row = 1; row < length && !current.isEmpty(); row++) {
      Set<MapRoomNode> next = new HashSet<>();
      for (MapRoomNode from : current) {
        for (MapEdge edge : childEdges(from)) {
          MapRoomNode to = nodes.get(key(edge.dstX, edge.dstY));
          if (to != null && to.y == from.y + 1 && matches(to, symbols.get(row))) {
            next.add(to);
          }
        }
      }
      forward.add(next);
      current = next;
    }
    if (forward.size() < length || forward.get(length - 1).isEmpty()) {
      return;
    }
    List<Set<MapRoomNode>> kept = new ArrayList<>();
    for (int row = 0; row < length; row++) {
      kept.add(new HashSet<MapRoomNode>());
    }
    kept.get(length - 1).addAll(forward.get(length - 1));
    for (int row = length - 2; row >= 0; row--) {
      for (MapRoomNode from : forward.get(row)) {
        for (MapEdge edge : childEdges(from)) {
          MapRoomNode to = nodes.get(key(edge.dstX, edge.dstY));
          if (to != null && to.y == from.y + 1 && kept.get(row + 1).contains(to)) {
            kept.get(row).add(from);
            break;
          }
        }
      }
    }
    if (kept.get(0).isEmpty()) {
      return;
    }
    List<MapRoomNode[]> edgeList = new ArrayList<>();
    Set<String> seen = new HashSet<>();
    for (int row = 0; row < length - 1; row++) {
      for (MapRoomNode from : kept.get(row)) {
        for (MapEdge edge : childEdges(from)) {
          MapRoomNode to = nodes.get(key(edge.dstX, edge.dstY));
          if (to == null || to.y != from.y + 1 || !kept.get(row + 1).contains(to)) {
            continue;
          }
          String id = from.x + "," + from.y + ">" + to.x + "," + to.y;
          if (seen.add(id)) {
            edgeList.add(new MapRoomNode[] {from, to});
          }
        }
      }
    }
    List<List<MapRoomNode>> list = new ArrayList<>();
    for (Set<MapRoomNode> row : kept) {
      list.add(new ArrayList<>(row));
    }
    route = list;
    edges = edgeList;
  }

  private static boolean matches(MapRoomNode node, String symbol) {
    String got = node.getRoomSymbol(Boolean.TRUE);  // true: the room's icon, not the "*" placeholder
    return got != null && got.equals(symbol);
  }

  @SuppressWarnings("unchecked")
  private static ArrayList<MapEdge> childEdges(MapRoomNode node) {
    ArrayList<?> raw = node.getEdges();
    return raw == null ? new ArrayList<MapEdge>() : (ArrayList<MapEdge>) raw;
  }

  private static long key(int x, int y) {
    return ((long) x << 32) ^ (y & 0xffffffffL);
  }

  /**
   * The node's centre on screen: the same placement as the game's own map node drawing
   * (J:map/MapRoomNode.java: `x * SPACING_X + OFFSET_X + offsetX`, and
   * `y * Settings.MAP_DST_Y + OFFSET_Y + DungeonMapScreen.offsetY + offsetY`), so the route
   * follows the map as it scrolls.
   */
  private static float cx(MapRoomNode node) {
    return node.x * privateFloat("SPACING_X") + MapRoomNode.OFFSET_X + node.offsetX;
  }

  private static float cy(MapRoomNode node) {
    return node.y * Settings.MAP_DST_Y + privateFloat("OFFSET_Y") + DungeonMapScreen.offsetY + node.offsetY;
  }

  private static float privateFloat(String name) {
    try {
      Field f = MapRoomNode.class.getDeclaredField(name);
      f.setAccessible(true);
      return f.getFloat(null);
    } catch (ReflectiveOperationException e) {
      throw new IllegalStateException("MapRoomNode." + name + " unreadable", e);
    }
  }

  private static void draw(SpriteBatch sb) {
    Texture pixel = ImageMaster.WHITE_SQUARE_IMG;
    Color before = sb.getColor();
    float s = Settings.scale;
    try {
      // A dark under-stroke, then the orange line, over every edge of every compatible route.
      sb.setColor(SHADE);
      for (MapRoomNode[] edge : edges) {
        segment(sb, pixel, cx(edge[0]), cy(edge[0]), cx(edge[1]), cy(edge[1]), 13.0F * s);
      }
      sb.setColor(PATH);
      for (MapRoomNode[] edge : edges) {
        segment(sb, pixel, cx(edge[0]), cy(edge[0]), cx(edge[1]), cy(edge[1]), 6.0F * s);
      }
      // A small marker on each node of the route, shared nodes once.
      for (List<MapRoomNode> row : route) {
        for (MapRoomNode node : row) {
          float x = cx(node);
          float y = cy(node);
          float w = 10.0F * s;
          sb.setColor(SHADE);
          sb.draw(pixel, x - w - 2.0F * s, y - w - 2.0F * s, 2.0F * w + 4.0F * s, 2.0F * w + 4.0F * s);
          sb.setColor(PATH);
          sb.draw(pixel, x - w, y - w, 2.0F * w, 2.0F * w);
        }
      }
    } finally {
      sb.setColor(before);
    }
  }

  /** A rotated rectangle from one point to the other, with a square cap at the start. */
  private static void segment(SpriteBatch sb, Texture pixel, float x1, float y1, float x2, float y2, float thick) {
    float dx = x2 - x1;
    float dy = y2 - y1;
    float len = (float) Math.sqrt(dx * dx + dy * dy);
    float degrees = (float) Math.toDegrees(Math.atan2(dy, dx));
    sb.draw(pixel, x1, y1 - 0.5F * thick, 0.0F, 0.5F * thick, len, thick, 1.0F, 1.0F, degrees, 0, 0,
        pixel.getWidth(), pixel.getHeight(), false, false);
    sb.draw(pixel, x1 - 0.5F * thick, y1 - 0.5F * thick, thick, thick);
  }
}
