// Gakuen K iOS touch controls: 12 buttons + hide toggle, drag to move, long-press to remap.
// Mirrors the Android GameActivity overlay. Keys are injected as SDL key events, so the shared
// frontend needs no changes. All state persists in NSUserDefaults. ARC required (-fobjc-arc).
#import <UIKit/UIKit.h>
#import <SDL3/SDL.h>

typedef struct { const char *cid; const char *label; SDL_Keycode key; } GKControl;
static const GKControl kControls[] = {
    {"up", "\u2191", SDLK_UP}, {"down", "\u2193", SDLK_DOWN},
    {"left", "\u2190", SDLK_LEFT}, {"right", "\u2192", SDLK_RIGHT},
    {"tri", "\u25b3", SDLK_V}, {"cir", "\u25cb", SDLK_C},
    {"crs", "\u00d7", SDLK_X}, {"sq", "\u25a1", SDLK_Z},
    {"l", "L", SDLK_Q}, {"r", "R", SDLK_E},
    {"sel", "\u9009\u62e9", SDLK_RSHIFT}, {"start", "\u5f00\u59cb", SDLK_RETURN},
};
static const int kControlCount = sizeof(kControls) / sizeof(kControls[0]);
static const char *kVitaNames[] = {"\u4e0a", "\u4e0b", "\u5de6", "\u53f3", "\u25b3", "\u25cb", "\u00d7", "\u25a1", "L", "R", "SELECT", "START"};

static NSString *GKKey(NSString *cid, NSString *suffix) { return [@"gakuenk_ctrl_" stringByAppendingString:[cid stringByAppendingString:suffix]]; }

// Default centers mirror the Android dp layout (1dp ~ 1pt): dpad left, face right, L/R top.
static CGPoint GKDefaultCenter(int i, CGSize s) {
    const CGFloat m = 16;
    switch (i) {
        case 0: return CGPointMake(m + 64 + 25, s.height - m - 112 - 24);
        case 1: return CGPointMake(m + 12 + 25, s.height - m - 8 - 24);
        case 2: return CGPointMake(m + 12 + 25, s.height - m - 60 - 24);
        case 3: return CGPointMake(m + 116 + 25, s.height - m - 60 - 24);
        case 4: return CGPointMake(s.width - m - 64 - 25, s.height - m - 112 - 24);
        case 5: return CGPointMake(s.width - m - 12 - 25, s.height - m - 60 - 24);
        case 6: return CGPointMake(s.width - m - 64 - 25, s.height - m - 8 - 24);
        case 7: return CGPointMake(s.width - m - 116 - 25, s.height - m - 60 - 24);
        case 8: return CGPointMake(m + 12 + 25, m + 8 + 24);
        case 9: return CGPointMake(s.width - m - 12 - 25, m + 8 + 24);
        case 10: return CGPointMake(s.width / 2 - 46, s.height - m - 8 - 24);
        default: return CGPointMake(s.width / 2 + 46, s.height - m - 8 - 24);
    }
}

@interface GKTouches : NSObject
@property (nonatomic) SDL_Window *window;
@property (nonatomic) UIWindow *uiwindow;
@property (nonatomic) NSMutableDictionary<NSString *, UIButton *> *buttons;
@property (nonatomic) NSMutableDictionary<NSString *, NSNumber *> *keys;
@property (nonatomic) NSMutableSet<NSNumber *> *held;
@property (nonatomic) UIButton *hide;
@property (nonatomic) BOOL editMode;
@end

@implementation GKTouches
- (void)pushKey:(SDL_Keycode)key down:(BOOL)down {
    SDL_Event ev;
    SDL_zero(ev);
    ev.type = down ? SDL_EVENT_KEY_DOWN : SDL_EVENT_KEY_UP;
    ev.key.windowID = SDL_GetWindowID(self.window);
    ev.key.key = key;
    SDL_Keymod mod = SDL_KMOD_NONE;
    ev.key.scancode = SDL_GetScancodeFromKey(key, &mod);
    ev.key.down = down;
    SDL_PushEvent(&ev);
}
- (void)releaseKey:(SDL_Keycode)key {
    NSNumber *n = @(key);
    if ([self.held containsObject:n]) { [self.held removeObject:n]; [self pushKey:key down:NO]; }
}
- (void)setup:(SDL_Window *)window {
    self.window = window;
    self.buttons = [NSMutableDictionary dictionary];
    self.keys = [NSMutableDictionary dictionary];
    self.held = [NSMutableSet set];
    [UIApplication sharedApplication].idleTimerDisabled = YES;
    SDL_PropertiesID props = SDL_GetWindowProperties(window);
    self.uiwindow = (__bridge UIWindow *)SDL_GetPointerProperty(props, SDL_PROP_WINDOW_UIKIT_WINDOW_POINTER, NULL);
    if (!self.uiwindow) return;
    NSUserDefaults *defs = [NSUserDefaults standardUserDefaults];
    CGSize s = self.uiwindow.bounds.size;
    for (int i = 0; i < kControlCount; i++) {
        NSString *cid = @(kControls[i].cid);
        SDL_Keycode key = (SDL_Keycode)[defs integerForKey:GKKey(cid, @"_key")];
        if (!key) key = kControls[i].key;
        self.keys[cid] = @(key);
        UIButton *b = [UIButton buttonWithType:UIButtonTypeSystem];
        NSString *label = [defs stringForKey:GKKey(cid, @"_text")];
        [b setTitle:(label ? label : @(kControls[i].label)) forState:UIControlStateNormal];
        b.titleLabel.font = [UIFont systemFontOfSize:17];
        b.backgroundColor = [[UIColor whiteColor] colorWithAlphaComponent:0.28];
        b.layer.cornerRadius = 8;
        b.frame = CGRectMake(0, 0, 56, 54);
        CGFloat cx = (CGFloat)[defs doubleForKey:GKKey(cid, @"_cx")];
        CGFloat cy = (CGFloat)[defs doubleForKey:GKKey(cid, @"_cy")];
        b.center = (cx > 0 && cy > 0) ? CGPointMake(cx, cy) : GKDefaultCenter(i, s);
        b.accessibilityIdentifier = cid;
        [b addTarget:self action:@selector(down:) forControlEvents:UIControlEventTouchDown];
        [b addTarget:self action:@selector(up:) forControlEvents:UIControlEventTouchUpInside | UIControlEventTouchUpOutside | UIControlEventTouchCancel];
        UILongPressGestureRecognizer *hold = [[UILongPressGestureRecognizer alloc] initWithTarget:self action:@selector(held:)];
        hold.minimumPressDuration = 0.6;
        hold.cancelsTouchesInView = NO;
        [b addGestureRecognizer:hold];
        UIPanGestureRecognizer *pan = [[UIPanGestureRecognizer alloc] initWithTarget:self action:@selector(drag:)];
        pan.cancelsTouchesInView = NO;
        [b addGestureRecognizer:pan];
        [self.uiwindow addSubview:b];
        self.buttons[cid] = b;
    }
    self.hide = [UIButton buttonWithType:UIButtonTypeSystem];
    [self.hide setTitle:@"\uff0d" forState:UIControlStateNormal];
    self.hide.backgroundColor = [[UIColor whiteColor] colorWithAlphaComponent:0.28];
    self.hide.layer.cornerRadius = 8;
    self.hide.frame = CGRectMake(s.width / 2 - 24, 56, 48, 32);
    [self.hide addTarget:self action:@selector(toggle:) forControlEvents:UIControlEventTouchUpInside];
    UILongPressGestureRecognizer *edit = [[UILongPressGestureRecognizer alloc] initWithTarget:self action:@selector(editMode:)];
    edit.minimumPressDuration = 0.6;
    edit.cancelsTouchesInView = NO;
    [self.hide addGestureRecognizer:edit];
    [self.uiwindow addSubview:self.hide];
}
- (void)down:(UIButton *)b {
    if (self.editMode) return;
    SDL_Keycode key = (SDL_Keycode)[self.keys[b.accessibilityIdentifier] integerValue];
    NSNumber *n = @(key);
    if (![self.held containsObject:n]) { [self.held addObject:n]; [self pushKey:key down:YES]; }
}
- (void)up:(UIButton *)b {
    [self releaseKey:(SDL_Keycode)[self.keys[b.accessibilityIdentifier] integerValue]];
}
- (void)toggle:(UIButton *)b {
    (void)b;
    BOOL anyVisible = NO;
    for (UIButton *x in self.buttons.allValues) if (!x.hidden) { anyVisible = YES; break; }
    for (UIButton *x in self.buttons.allValues) x.hidden = anyVisible;
    if (!self.editMode) [self.hide setTitle:(anyVisible ? @"\uff0b" : @"\uff0d") forState:UIControlStateNormal];
}
- (void)setEdit:(BOOL)on {
    self.editMode = on;
    if (on) for (UIButton *x in self.buttons.allValues) x.hidden = NO;
    [self.hide setTitle:(on ? @"\u270e" : @"\uff0d") forState:UIControlStateNormal];
}
- (void)editMode:(UILongPressGestureRecognizer *)g {
    if (g.state == UIGestureRecognizerStateBegan) [self setEdit:!self.editMode];
}
- (void)drag:(UIPanGestureRecognizer *)g {
    if (!self.editMode) return;
    UIButton *b = (UIButton *)g.view;
    if (g.state == UIGestureRecognizerStateChanged) {
        CGPoint t = [g translationInView:self.uiwindow];
        CGPoint c = b.center;
        c.x = fmin(fmax(c.x + t.x, 28), self.uiwindow.bounds.size.width - 28);
        c.y = fmin(fmax(c.y + t.y, 27), self.uiwindow.bounds.size.height - 27);
        b.center = c;
        [g setTranslation:CGPointZero inView:self.uiwindow];
    } else if (g.state == UIGestureRecognizerStateEnded) {
        NSUserDefaults *defs = [NSUserDefaults standardUserDefaults];
        [defs setDouble:b.center.x forKey:GKKey(b.accessibilityIdentifier, @"_cx")];
        [defs setDouble:b.center.y forKey:GKKey(b.accessibilityIdentifier, @"_cy")];
    }
}
- (void)held:(UILongPressGestureRecognizer *)g {
    if (g.state != UIGestureRecognizerStateBegan || !self.editMode) return;
    UIButton *b = (UIButton *)g.view;
    [self releaseKey:(SDL_Keycode)[self.keys[b.accessibilityIdentifier] integerValue]];
    UIAlertController *sheet = [UIAlertController alertControllerWithTitle:@"\u6539\u952e" message:nil preferredStyle:UIAlertControllerStyleActionSheet];
    for (int i = 0; i < kControlCount; i++) {
        NSString *title = [NSString stringWithFormat:@"%s (%@)", kControls[i].label, @(kVitaNames[i])];
        [sheet addAction:[UIAlertAction actionWithTitle:title style:UIAlertActionStyleDefault handler:^(UIAlertAction *a) {
            (void)a;
            NSString *cid = b.accessibilityIdentifier;
            self.keys[cid] = @(kControls[i].key);
            [b setTitle:@(kControls[i].label) forState:UIControlStateNormal];
            NSUserDefaults *defs = [NSUserDefaults standardUserDefaults];
            [defs setInteger:kControls[i].key forKey:GKKey(cid, @"_key")];
            [defs setObject:@(kControls[i].label) forKey:GKKey(cid, @"_text")];
        }]];
    }
    [sheet addAction:[UIAlertAction actionWithTitle:@"\u53d6\u6d88" style:UIAlertActionStyleCancel handler:nil]];
    if (sheet.popoverPresentationController) {
        sheet.popoverPresentationController.sourceView = b;
        sheet.popoverPresentationController.sourceRect = b.bounds;
    }
    UIViewController *vc = self.uiwindow.rootViewController;
    if (!vc) return;
    while (vc.presentedViewController) vc = vc.presentedViewController;
    [vc presentViewController:sheet animated:YES completion:nil];
}
@end

static GKTouches *gTouches = nil;
void gakuenk_ios_init_touch(SDL_Window *window) {
    if (gTouches) return;
    gTouches = [[GKTouches alloc] init];
    [gTouches setup:window];
}
