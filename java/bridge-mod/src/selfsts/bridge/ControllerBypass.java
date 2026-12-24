package selfsts.bridge;

import java.lang.reflect.Field;

/**
 * Optional workaround for Windows machines whose legacy DirectInput cannot initialize.
 *
 * <p>Slay the Spire's {@code CInputHelper.initializeIfAble()} calls
 * {@code Controllers.getControllers()} from libGDX the first time the game window becomes active.
 * On an affected system that native call aborts the JVM through
 * {@code gdx-controllers-desktop64.dll} before the run starts (Windows event 0x40000015,
 * "Win32InputManager >> Not able to init DirectX8 Input!").  Java exceptions cannot catch that
 * native abort.  Setting the helper's own {@code initializedController} latch before the first
 * active frame makes the method return early, without modifying the game's jar.
 *
 * <p>Enabled only by {@code -Dselfsts.skipcontroller=1}; normal launches keep the game's
 * controller behaviour unchanged.  The mouse, keyboard and all other input paths are unaffected.
 */
public final class ControllerBypass {
  public static final String PROPERTY = "selfsts.skipcontroller";

  private ControllerBypass() {
  }

  /** Called from {@code HudOverlay.initialize()} before the first game frame. */
  public static void installIfRequested() {
    if (!"1".equals(System.getProperty(PROPERTY))) {
      return;
    }
    try {
      Class<?> helper = Class.forName("com.megacrit.cardcrawl.helpers.controller.CInputHelper");
      Field field = helper.getDeclaredField("initializedController");
      field.setAccessible(true);
      field.setBoolean(null, true);
      System.out.println("[selfsts] controller DirectInput initialization bypassed (" + PROPERTY + "=1)");
    } catch (Throwable t) {
      System.err.println("[selfsts] could not bypass controller DirectInput initialization: " + t);
    }
  }
}
