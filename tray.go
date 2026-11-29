package main

import (
	"fmt"
	"log"
	"path/filepath"
	"time"

	"fyne.io/systray"
)

// refreshEvery is how often the tray checks for new numbers. It also checks
// whenever its menu opens. A check is cheap, and only redraws if something
// changed.
const refreshEvery = 5 * time.Second

// tray holds the menu items and preferences. All changes happen on the
// goroutine running loop, so no locking is needed.
type tray struct {
	prefs     Prefs
	prefsPath string
	cachePath string
	tokens    *tokenMeter
	loggedIn  *accountWatcher
	drawn     string // what's on screen, to skip redrawing the same thing

	status, reset, low, pace, account, updated *systray.MenuItem
	styleItems                                 map[string]*systray.MenuItem
	refresh, showPercent, quit                 *systray.MenuItem
}

func runTray() {
	t := &tray{
		prefsPath: prefsPath(),
		cachePath: cachePath(),
		tokens:    newTokenMeter(filepath.Join(claudeDir(), "projects")),
		loggedIn:  &accountWatcher{path: claudeAccountFile()},
	}
	t.prefs = loadPrefs(t.prefsPath)
	systray.Run(t.buildMenu, nil)
}

// buildMenu creates the menu once the tray is ready, then starts the loop.
func (t *tray) buildMenu() {
	systray.SetTooltip(manifest.Name)

	t.status = disabledItem()
	t.reset = disabledItem()
	t.low = disabledItem()
	t.pace = disabledItem()
	t.account = disabledItem()
	t.updated = disabledItem()
	systray.AddSeparator()

	t.refresh = systray.AddMenuItem("Refresh now", "Re-read the latest usage Claude Code reported")

	styleMenu := systray.AddMenuItem("Style", "")
	t.styleItems = map[string]*systray.MenuItem{}
	for _, s := range manifest.Styles {
		t.styleItems[s.ID] = styleMenu.AddSubMenuItemCheckbox(s.Name, s.Description, s.ID == t.prefs.Style)
	}
	t.showPercent = systray.AddMenuItemCheckbox("Show percentage", "Show the number beside the icon", t.prefs.ShowPercent)
	systray.AddSeparator()
	t.quit = systray.AddMenuItem("Quit", "")

	go t.loop()
}

func disabledItem() *systray.MenuItem {
	item := systray.AddMenuItem("", "")
	item.Disable()
	return item
}

// loop handles clicks, the menu opening and the refresh timer until Quit is
// chosen. Every event ends in an update at the top of the loop.
func (t *tray) loop() {
	styleClicked := make(chan string)
	for id, item := range t.styleItems {
		go forwardClicks(item, id, styleClicked)
	}
	ticker := time.NewTicker(refreshEvery)
	defer ticker.Stop()

	for {
		t.update()
		select {
		case <-ticker.C:
		case <-systray.TrayOpenedCh:
		case <-t.refresh.ClickedCh:
			t.drawn = "" // redraw even if nothing changed
		case id := <-styleClicked:
			t.prefs.Style = id
			t.savePrefs()
		case <-t.showPercent.ClickedCh:
			t.prefs.ShowPercent = !t.prefs.ShowPercent
			t.savePrefs()
		case <-t.quit.ClickedCh:
			systray.Quit()
			return
		}
	}
}

// forwardClicks sends id to out each time item is clicked, so one select can
// serve a whole submenu.
func forwardClicks(item *systray.MenuItem, id string, out chan<- string) {
	for range item.ClickedCh {
		out <- id
	}
}

func (t *tray) savePrefs() {
	if err := t.prefs.save(t.prefsPath); err != nil {
		log.Printf("saving preferences: %v", err)
	}
}

// update redraws the icon and menu from the cache, the transcripts and the
// preferences.
func (t *tray) update() {
	usage, err := loadUsage(t.cachePath)
	if err != nil {
		log.Print(err)
	}
	style := styleByID(t.prefs.Style)
	now := time.Now()
	v := buildView(viewInput{
		Usage:          usage,
		Style:          style,
		ShowPercent:    t.prefs.ShowPercent,
		TokensLastHour: t.tokens.lastHour(now),
		LoggedIn:       t.loggedIn.current(),
		Now:            now,
	})
	theme := systemTheme()
	key := fmt.Sprint(v, style.ID, theme, t.prefs)
	if key == t.drawn {
		return
	}
	t.drawn = key

	if icon, err := trayIcon(style.ID, theme, v.Level); err == nil {
		systray.SetIcon(icon)
		fitStatusIcon()
	} else {
		log.Printf("loading icon: %v", err)
	}
	systray.SetTitle(v.Title) // macOS and Linux only; Windows shows the tooltip
	systray.SetTooltip(v.Tooltip)

	setLine(t.status, v.Status)
	setLine(t.reset, v.Reset)
	setLine(t.low, v.Low)
	setLine(t.pace, v.Pace)
	setLine(t.account, v.Account)
	setLine(t.updated, v.Updated)
	for id, item := range t.styleItems {
		setChecked(item, id == style.ID)
	}
	setChecked(t.showPercent, t.prefs.ShowPercent)
}

// setLine shows a menu line with the given text, or hides it when empty.
func setLine(item *systray.MenuItem, text string) {
	if text == "" {
		item.Hide()
		return
	}
	item.SetTitle(text)
	item.Show()
}

func setChecked(item *systray.MenuItem, checked bool) {
	if checked {
		item.Check()
	} else {
		item.Uncheck()
	}
}
