import sys; sys.path.insert(0, "e2e")
import os, unittest, desktop, test_passwords as t
os.makedirs("shots", exist_ok=True)
class Look(t.PasswordsTest):
    n = 0
    def shot(self, name):
        desktop.wait_until_still(); Look.n += 1
        desktop.screenshot().SaveFile(f"shots/{Look.n:02}-{name}.png", desktop.wx.BITMAP_TYPE_PNG)
        try: print(name, self.titles(), self.blocks("Diary"), flush=True)
        except Exception as e: print(name, e, flush=True)
    def test_password_opens_page_after_restart(self):
        self.start(); self.add_page("Diary", "Monday"); self.lock_page("secret"); self.shot("locked")
        self.press("Ctrl+N"); self.shot("cmd-n"); self.type("Work"); self.shot("typed-work")
        self.restart(); self.shot("restarted")
        self.enter_password("wrong"); self.shot("wrong")
        self.press("Ctrl+A"); self.enter_password("secret"); self.shot("secret")
        self.click_first_line(); self.type(" evening"); self.shot("evening")
    def test_search_hides_text_of_locked_page(self):
        self.start(); self.add_page("Diary", "Monday"); self.lock_page("secret")
        mid = (self.window.left + 240 + self.window.right) // 2
        self.click(mid, self.window.top + 300); self.press("Ctrl+K"); self.shot("clicked-cmd-k")
del t.PasswordsTest
unittest.main()
