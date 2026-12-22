from pathlib import Path
from streamlit.testing.v1 import AppTest
a=AppTest.from_file(str(Path(__file__).with_name('app.py')),default_timeout=40).run()
assert not a.exception
def click(label):
    next(b for b in a.button if b.label.startswith(label)).click().run()
    assert not a.exception
click('Approve')
click('Advance')
click('Advance')
assert a.metric[1].value=='$360.00' and not any(b.label.startswith('Approve') for b in a.button)
click('Reset')
click('Advance')
click('Advance')
assert a.metric[1].value=='$0.00' and not any(b.label.startswith('Approve') for b in a.button)
for name in a.selectbox[0].options:
    a.selectbox[0].select(name).run()
    assert not a.exception
for tab in ('Ledger','Model test'):
    a.radio[0].set_value(tab).run()
    assert not a.exception
print("Passed both payment histories, all seven scenarios and both report views.")
