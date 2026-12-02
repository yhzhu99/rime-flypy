"""Exercise the real installed Rime C API against an isolated user directory."""
import ctypes as c
from pathlib import Path
import json
import os
import sys
import re
import shutil
import tempfile
import time

sys.stdout.reconfigure(encoding='utf-8')

root = Path(__file__).resolve().parent.parent
if len(sys.argv) not in (3, 4) or (len(sys.argv) == 4 and sys.argv[3] != '--bim'):
    raise SystemExit("Usage: python tests/librime_behavior.py LIBRIME_LIBRARY SHARED_DATA_DIR [--bim]")
dll_path = Path(sys.argv[1]).resolve()
shared_dir = Path(sys.argv[2]).resolve()
sandbox = tempfile.TemporaryDirectory(prefix="rime-flypy-test-")
user_dir = Path(sandbox.name)
bim = len(sys.argv) == 4
if bim:
    from zipfile import ZipFile

    sys.path.insert(0, str(root))
    from platforms.ios.package import build_archives

    schema_zip, theme_zip = build_archives(user_dir)
    with ZipFile(schema_zip) as archive:
        archive.extractall(user_dir / 'schema')
    user_dir = user_dir / 'schema/flypy'
else:
    for source in root.glob("*.yaml"):
        shutil.copy2(source, user_dir / source.name)
    for directory in ("flypy", "lua"):
        shutil.copytree(root / directory, user_dir / directory)
if os.name == "nt":
    dll_directory = os.add_dll_directory(str(dll_path.parent))
dll = c.CDLL(str(dll_path))

class Traits(c.Structure):
    _fields_ = [('data_size', c.c_int)] + [(n, c.c_char_p) for n in (
        'shared_data_dir', 'user_data_dir', 'distribution_name', 'distribution_code_name',
        'distribution_version', 'app_name')] + [('modules', c.POINTER(c.c_char_p)),
        ('min_log_level', c.c_int), ('log_dir', c.c_char_p),
        ('prebuilt_data_dir', c.c_char_p), ('staging_dir', c.c_char_p)]

class Commit(c.Structure):
    _fields_ = [('data_size', c.c_int), ('text', c.c_char_p)]

class Status(c.Structure):
    _fields_ = [('data_size', c.c_int), ('schema_id', c.c_char_p), ('schema_name', c.c_char_p)] + [
        (n, c.c_int) for n in ('is_disabled', 'is_composing', 'is_ascii_mode', 'is_full_shape',
                            'is_simplified', 'is_traditional', 'is_ascii_punct')]

class Composition(c.Structure):
    _fields_ = [(n, c.c_int) for n in ('length', 'cursor_pos', 'sel_start', 'sel_end')] + [('preedit', c.c_char_p)]

class Candidate(c.Structure):
    _fields_ = [('text', c.c_char_p), ('comment', c.c_char_p), ('reserved', c.c_void_p)]

class Menu(c.Structure):
    _fields_ = [(n, c.c_int) for n in ('page_size', 'page_no', 'is_last_page', 'highlighted_candidate_index', 'num_candidates')] + [('candidates', c.POINTER(Candidate)), ('select_keys', c.c_char_p)]

class Context(c.Structure):
    _fields_ = [('data_size', c.c_int), ('composition', Composition), ('menu', Menu),
                ('commit_text_preview', c.c_char_p), ('select_labels', c.POINTER(c.c_char_p))]

def api(name, result, *args):
    fn = getattr(dll, name)
    fn.restype = result
    fn.argtypes = list(args)
    return fn

sid_t = c.c_size_t
setup = api('RimeSetup', None, c.POINTER(Traits))
initialize = api('RimeInitialize', None, c.POINTER(Traits))
finalize = api('RimeFinalize', None)
maintain = api('RimeStartMaintenance', c.c_int, c.c_int)
join = api('RimeJoinMaintenanceThread', None)
create = api('RimeCreateSession', sid_t)
destroy = api('RimeDestroySession', c.c_int, sid_t)
select = api('RimeSelectSchema', c.c_int, sid_t, c.c_char_p)
process = api('RimeProcessKey', c.c_int, sid_t, c.c_int, c.c_int)
simulate = api('RimeSimulateKeySequence', c.c_int, sid_t, c.c_char_p)
set_option = api('RimeSetOption', None, sid_t, c.c_char_p, c.c_int)
get_option = api('RimeGetOption', c.c_int, sid_t, c.c_char_p)
clear = api('RimeClearComposition', None, sid_t)
get_commit = api('RimeGetCommit', c.c_int, sid_t, c.POINTER(Commit))
free_commit = api('RimeFreeCommit', c.c_int, c.POINTER(Commit))
get_status = api('RimeGetStatus', c.c_int, sid_t, c.POINTER(Status))
free_status = api('RimeFreeStatus', c.c_int, c.POINTER(Status))
get_context = api('RimeGetContext', c.c_int, sid_t, c.POINTER(Context))
free_context = api('RimeFreeContext', c.c_int, c.POINTER(Context))

traits = Traits()
traits.data_size = c.sizeof(Traits) - c.sizeof(c.c_int)
traits.shared_data_dir = str(shared_dir).encode()
traits.user_data_dir = str(user_dir).encode()
if os.name == 'nt' and not bim:
    traits.distribution_code_name = b'Weasel'
traits.app_name = b'rime.shift_verification'
traits.min_log_level = 2
traits.log_dir = str(user_dir).encode()
setup(c.byref(traits))
initialize(c.byref(traits))


results=[]


def check_bim(session):
    def send(sequence):
        for char in sequence:
            process(session, ord(char), 0)

    def candidates():
        context = Context()
        context.data_size = c.sizeof(Context) - c.sizeof(c.c_int)
        assert get_context(session, c.byref(context))
        try:
            return [(item.text.decode(), item.comment.decode() if item.comment else '')
                    for item in context.menu.candidates[:context.menu.num_candidates]]
        finally:
            free_context(c.byref(context))

    def commit():
        value = Commit()
        value.data_size = c.sizeof(Commit) - c.sizeof(c.c_int)
        if not get_commit(session, c.byref(value)):
            return ''
        try:
            return value.text.decode()
        finally:
            free_commit(c.byref(value))

    send('nihc ')
    assert commit() == '你好'
    send('xhyxn')
    assert commit() == '小鹤音形'
    send(' ')
    assert commit() == '你'
    send(';w ')
    assert commit() == '？'
    send('n')
    second, _ = candidates()[1]
    send(';')
    assert commit() == second
    assert simulate(session, b'{`}irx')
    assert any(text == '你' and 'nirx' in comment for text, comment in candidates()), candidates()
    clear(session)
    send('orq')
    assert any(re.fullmatch(r'\d{4}年\d{2}月\d{2}日', text) for text, comment in candidates())
    clear(session)
    send('=1+')
    assert not candidates()
    send('2')
    assert ('1+2=3', '') in candidates(), candidates()
    clear(session)
    send('n')
    assert candidates()[0][0] == '你'
    assert simulate(session, b'{Return}')
    assert commit() == 'n' and not candidates()
    set_option(session, b'ascii_mode', True)
    assert process(session, ord('a'), 0) == 0
    with ZipFile(theme_zip) as theme:
        import yaml

        config = yaml.safe_load(theme.read('flypy-ios/theme.yaml'))
    tilde_event = config['preset_keys']['__patch']['commit_half_tilde_no_functional']['text']
    for ascii_mode in (True, False):
        set_option(session, b'ascii_mode', ascii_mode)
        assert simulate(session, tilde_event.encode('ascii'))
        assert commit() == '~' and not candidates() and bool(get_option(session, b'ascii_mode')) == ascii_mode
        assert not process(session, ord('~'), 1 << 30) and not commit()
    send('n')
    assert candidates()[0][0] == '你'
    assert simulate(session, tilde_event.encode('ascii'))
    assert commit() == '你~' and not candidates() and not get_option(session, b'ascii_mode')
    send('n')
    assert candidates()
    assert simulate(session, b'{Escape}')
    assert not candidates() and not commit() and not get_option(session, b'ascii_mode')
    send('n ')
    assert commit() == '你'
    print('BiM archive: words, four-code rollover, quick symbols, reverse lookup, Lua date/calculator, raw commit, ASCII and cancel OK')


try:
    if maintain(1): join()
    sid=create()
    assert sid and select(sid,b'flypy')
    if bim:
        check_bim(sid)
        sys.exit(0)
    def mode(): return bool(get_option(sid,b'ascii_mode'))
    def check(name,ok):
        assert ok,name
        results.append(name)
    def tap(key,mask=0):
        a=process(sid,key,mask)
        b=process(sid,key,(1<<30)|mask)
        return a,b
    def committed():
        value=Commit(); value.data_size=c.sizeof(Commit)-c.sizeof(c.c_int)
        if not get_commit(sid,c.byref(value)): return ''
        text=value.text.decode('utf8'); free_commit(c.byref(value)); return text
    def composing():
        status=Status(); status.data_size=c.sizeof(Status)-c.sizeof(c.c_int)
        assert get_status(sid,c.byref(status))
        result=bool(status.is_composing); free_status(c.byref(status)); return result
    weasel = traits.distribution_code_name == b'Weasel'

    def check_english_letter(label):
        handled = process(sid,ord('a'),0)
        check(label, mode() and handled == int(weasel) and committed() == ('a' if weasel else ''))

    shift_keys = ((0xffe1, 'Left Shift'), (0xffe2, 'Right Shift'))
    for initial in (False,True):
        clear(sid); set_option(sid,b'ascii_mode',initial)
        check('F13 consumes press/release from '+str(initial),tap(0xffca)==(1,1))
        check('F13 selects Chinese from '+str(initial),not mode())
        tap(0xffca)
        check('Repeated F13 stays Chinese '+str(initial),not mode())
        for shift_key, name in shift_keys:
            tap(0xffca)
            tap(shift_key,1)
            check(name+' selects English after F13 '+str(initial),mode())
            tap(shift_key,1)
            check('Repeated '+name+' stays English '+str(initial),mode())
        set_option(sid,b'ascii_mode',initial)
        for key,mask,label in [(0xffe9,8,'Logical left Alt'),(0xffea,8,'Logical right Alt')]:
            tap(key,mask)
            check(label+' preserves mode '+str(initial),mode()==initial)
        for shift_key, name in shift_keys:
            process(sid,shift_key,1); process(sid,ord('A'),1)
            process(sid,ord('A'),(1<<30)|1); process(sid,shift_key,1<<30)
            check(name+'+A preserves mode '+str(initial),mode()==initial)
            committed()
    clear(sid); set_option(sid,b'ascii_mode',True); tap(0xffca)
    process(sid,ord('n'),0)
    check('Chinese input starts composing',composing())
    tap(0xffca)
    check('Repeated Chinese selection preserves composition',composing() and not mode())
    check('F13 does not prematurely commit',committed()=='')
    process(sid,ord(' '),0)
    text=committed()
    check('Chinese text commits after F13',text=='你')
    tap(0xffe1,1)
    check_english_letter('English letter uses the frontend text route after Shift')
    if weasel:
        def mixed_burst(shift_key):
            tap(shift_key, 1)
            for char in 'Hello':
                assert tap(ord(char), int(char.isupper()))[0] == 1
            tap(0xffca)
            for char in 'nihc ':
                tap(ord(char))
            tap(0xffe2,1)
            tap(ord('X'),2)
            return committed() == 'Hello你好X' and not composing() and mode()
        check('Delayed commit reads preserve mixed text in 100 rapid switches',
              all(mixed_burst(shift_keys[index % 2][0]) for index in range(100)))
        for mask in (4, 8, 4 | 8, 4 | 1, 1 << 26, 1 << 28):
            check('Modified letter passes through '+str(mask), tap(ord('c'),mask)[0] == 0 and committed() == '')
        for char in ' 1.':
            check('Non-letter passes through '+repr(char), tap(ord(char))[0] == 0 and committed() == '')
        check('Letter release alone never inserts text', process(sid,ord('a'),1<<30)==0 and committed()=='')
        check('Held English letter commits once per press including repeat',
              process(sid,ord('a'),0) and process(sid,ord('a'),0) and not process(sid,ord('a'),1<<30) and committed()=='aa')
    tap(0xffca)
    process(sid,ord('n'),0)
    check('Pending input before fixed English selection',composing())
    tap(0xffe1,1)
    check('Fixed English finishes pending composition',mode() and not composing())
    check('Fixed English commits raw code instead of Chinese candidate',committed()=='n')
    tap(0xffe1,1)
    check('Repeated fixed English does not duplicate code',mode() and committed()=='')
    for schema in (b'flypy', b'flypydz'):
        assert select(sid, schema)
        label = schema.decode()
        for shift_key, name in shift_keys:
            tap(0xffca)
            for char in 'ni': process(sid,ord(char),0)
            tap(shift_key,1)
            check(label+' '+name+' commits full raw code on fixed English',mode() and not composing() and committed()=='ni')
            tap(shift_key,1)
            check(label+' repeated '+name+' does not duplicate code',mode() and committed()=='')
        tap(0xffca)
        process(sid,ord('n'),0)
        tap(0xff1b)
        check(label+' Escape cancels code without committing or changing mode',not composing() and not mode() and committed()=='')
        for shift_key, name in shift_keys:
            process(sid,ord('n'),0)
            process(sid,shift_key,1)
            time.sleep(0.55)
            process(sid,shift_key,(1<<30)|1)
            check(label+' long '+name+' hold preserves Chinese composition',composing() and not mode() and committed()=='')
            clear(sid)
            process(sid,shift_key,1); process(sid,ord('A'),1)
            process(sid,ord('A'),(1<<30)|1); process(sid,shift_key,1<<30)
            check(label+' '+name+' chord does not force English',not mode())
            committed(); clear(sid)
    assert select(sid,b'flypy')
    tap(0xffca)
    for char in 'orq': process(sid,ord(char),0)
    context=Context();context.data_size=c.sizeof(Context)-c.sizeof(c.c_int)
    assert get_context(sid,c.byref(context))
    candidates=[context.menu.candidates[i].text.decode('utf8') for i in range(context.menu.num_candidates)]
    check('Existing Lua date translator works',any(re.fullmatch(r'\d{4}年\d{2}月\d{2}日',x) for x in candidates))
    free_context(c.byref(context));clear(sid)
    first = sid
    tap(0xffe1,1)
    sid = create()
    assert sid and select(sid,b'flypy')
    second = sid
    check('New application session inherits shared English despite schema reset',mode())
    check_english_letter('First English letter uses the frontend text route in a new application')
    tap(0xffca)
    check('Chinese selection propagates to inactive application',not get_option(first,b'ascii_mode'))
    process(sid,ord('n'),0)
    sid = first
    tap(0xffe2,1)
    check('English selection propagates without committing another application input',get_option(second,b'ascii_mode') and committed()=='')
    sid = second
    check('Shared language change does not fabricate another application commit',committed()=='')
    clear(sid)
    tap(0xffca)
    process(sid,ord('n'),0)
    tap(0xffe1,1)
    check('Shared fixed English still commits raw code in the active application',committed()=='n' and mode())
    sid = first
    check('Raw code is never committed into inactive application',committed()=='' and mode())
    assert select(second,b'flypydz')
    check('Reloading a schema preserves the global language',get_option(second,b'ascii_mode'))
    assert destroy(second)
    tap(0xffca)
    check('Destroying another session does not break language switching',not mode())
    report={'passed':len(results),'scope':'Real librime library with an isolated repository configuration. No OS keyboard events are injected.','tests':results,'chinese_output':text}
    print(json.dumps(report,ensure_ascii=False,indent=2))
finally:
    finalize()
    sandbox.cleanup()
