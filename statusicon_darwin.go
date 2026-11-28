package main

/*
#cgo CFLAGS: -x objective-c
#cgo LDFLAGS: -framework Cocoa
#import <Cocoa/Cocoa.h>

// systray always sizes the menu bar icon to 16x16 points, which squashes a
// wide icon. Resize it to 16 points tall, keeping its proportions.
static void fitStatusIcon(void) {
	dispatch_async(dispatch_get_main_queue(), ^{
		@try {
			// systray keeps its status item in its app delegate's statusItem ivar.
			NSStatusItem *item = [(NSObject *)[NSApp delegate] valueForKey:@"statusItem"];
			NSImage *image = item.button.image;
			NSImageRep *rep = image.representations.firstObject;
			if (rep == nil || rep.pixelsHigh == 0) {
				return;
			}
			CGFloat height = 16;
			image.size = NSMakeSize(round(height * rep.pixelsWide / rep.pixelsHigh), height);
			item.button.image = nil;
			item.button.image = image;
		} @catch (NSException *e) {
			// A systray change; the icon just stays square.
		}
	});
}
*/
import "C"

// fitStatusIcon lets a wide icon show at its real width in the menu bar.
// Call it after each systray.SetIcon.
func fitStatusIcon() {
	C.fitStatusIcon()
}
