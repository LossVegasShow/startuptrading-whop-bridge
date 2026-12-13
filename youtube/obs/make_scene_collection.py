"""Build StartUpTrading-Live.json, an OBS scene collection (Scene Collection > Import).

    python youtube/obs/make_scene_collection.py

Scenes carry the [tokens] the overlay listens for, so switching scenes in OBS switches the
overlay too. Chart and camera are placeholders (Windows sources): pick the NinjaTrader window
and the webcam once after import. See youtube/LIVE_OVERLAY.md section 3.
"""
import json, pathlib, uuid

OVERLAY_URL = 'https://activate.startuptrading.com/overlay/live'
NS = uuid.UUID('5b3c1f0e-6a1a-4ff0-9a6a-ff6a1aff6a1a')
uid = lambda name: str(uuid.uuid5(NS, name))   # stable ids, so re-running gives the same file


def source(kind, name, settings):
    return {'id': kind, 'versioned_id': kind, 'name': name, 'uuid': uid(name), 'settings': settings,
            'enabled': True, 'flags': 0, 'volume': 1.0, 'balance': 0.5, 'mixers': 255, 'muted': False,
            'sync': 0, 'monitoring_type': 0, 'deinterlace_mode': 0, 'deinterlace_field_order': 0,
            'private_settings': {}, 'hotkeys': {}, 'filters': []}


def item(i, name, pos=(0, 0), bounds=None):
    it = {'name': name, 'source_uuid': uid(name), 'id': i, 'visible': True, 'locked': False, 'rot': 0.0,
          'pos': {'x': pos[0], 'y': pos[1]}, 'scale': {'x': 1.0, 'y': 1.0}, 'align': 5,
          'bounds_type': 0, 'bounds_align': 0, 'bounds': {'x': 0.0, 'y': 0.0},
          'crop_left': 0, 'crop_top': 0, 'crop_right': 0, 'crop_bottom': 0,
          'scale_filter': 'disable', 'blend_method': 'default', 'blend_type': 'normal', 'private_settings': {}}
    if bounds:   # scale to fit inside the box, keeping aspect ratio
        it.update(bounds_type=2, bounds={'x': bounds[0], 'y': bounds[1]})
    return it


def scene(name, items):
    return source('scene', name, {'id_counter': len(items), 'custom_size': False, 'items': items})


OVERLAY, CHART, CAM = 'SUT Overlay', 'Chart (NinjaTrader)', 'Camera'
sources = [
    source('browser_source', OVERLAY, {
        'url': OVERLAY_URL, 'width': 1920, 'height': 1080, 'fps_custom': False,
        'shutdown': False, 'restart_when_active': False, 'reroute_audio': False,
        'webpage_control_level': 1,   # "Read access to OBS status information": lets the overlay see the scene name
        'css': ''}),
    source('window_capture', CHART, {'method': 0, 'cursor': False, 'client_area': True}),
    source('dshow_input', CAM, {}),
]


def chart_scene(name):
    return scene(name, [item(1, CHART, (0, 60), (1920, 840)), item(2, CAM, (1504, 78), (400, 225)), item(3, OVERLAY)])


scenes = [
    scene('Starting [starting]', [item(1, OVERLAY)]),
    chart_scene('Chart'),
    chart_scene('Chart [scanner]'),
    chart_scene('Chart [atr]'),
    scene('Break [brb]', [item(1, OVERLAY)]),
    scene('Ending [ending]', [item(1, OVERLAY)]),
]

collection = {
    'name': 'StartUpTrading Live',
    'current_scene': 'Starting [starting]', 'current_program_scene': 'Starting [starting]',
    'scene_order': [{'name': s['name']} for s in scenes],
    'sources': sources + scenes, 'groups': [],
    'transitions': [], 'current_transition': 'Fade', 'transition_duration': 300,
    'quick_transitions': [], 'saved_projectors': [], 'preview_locked': False,
    'scaling_enabled': False, 'scaling_level': 0, 'scaling_off_x': 0.0, 'scaling_off_y': 0.0,
    'virtual-camera': {'type2': 3}, 'modules': {},
}

out = pathlib.Path(__file__).with_name('StartUpTrading-Live.json')
out.write_text(json.dumps(collection, indent=2) + '\n')
print('wrote', out)
