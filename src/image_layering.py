import cv2
import numpy as np
import pyautogui

MAP_SEARCH_SIZES = (2048, 4096)  # map size in px used for matching: the fast one first, then the thorough one
MIN_MATCHES = 10                 # fewer agreeing points than this is not a reliable match
SIFT_OFFSET = 0.25               # OpenCV reports SIFT points 0.25px too far right/down

class ImageCache:
    def __init__(self):
        self.memory_cache = {}

    def get_image(self, key):
        return self.memory_cache.get(key)

    def store_image(self, key, image):
        self.memory_cache[key] = image


image_cache = ImageCache()


def get_cached_image(map_name):
    """Full-resolution decoded minimap (used to decide whether to refetch map data)."""
    return image_cache.get_image(f"{map_name}_full")


def _get_full_minimap(image_data, map_name):
    key = f"{map_name}_full"
    cached = image_cache.get_image(key)
    if cached is not None:
        return cached
    image_cache.memory_cache.clear()  # only keep the current map, each one takes over 100 MB
    decoded = cv2.imdecode(np.frombuffer(image_data, np.uint8), cv2.IMREAD_COLOR)
    image_cache.store_image(key, decoded)
    return decoded


def _get_map_features(full, map_name, search_size):
    """SIFT points and search index of the map. Slow, so done once per map"""
    key = f"{map_name}_features_{search_size}"
    cached = image_cache.get_image(key)
    if cached is None:
        scale = min(1.0, search_size / max(full.shape[:2]))
        small = cv2.resize(cv2.cvtColor(full, cv2.COLOR_BGR2GRAY), None, fx=scale, fy=scale,
                           interpolation=cv2.INTER_AREA)
        keypoints, descriptors = cv2.SIFT_create().detectAndCompute(small, None)
        index = cv2.FlannBasedMatcher(dict(algorithm=1, trees=4), dict(checks=48))
        index.add([descriptors])
        index.train()
        cached = (_points(keypoints) / scale, index)
        image_cache.store_image(key, cached)
    return cached


def _points(keypoints):
    """Keypoint positions measured from the image edge instead of the first pixel center"""
    return np.float64([k.pt for k in keypoints]) + 0.5 - SIFT_OFFSET


def locate(screenshot, full, map_name):
    """Finds the screenshot on the map: map position = screenshot position * scale + offset.

    The in-game map is never rotated or tilted, so only zoom and position are solved for.
    """
    for search_size in MAP_SEARCH_SIZES:
        try:
            return _locate(screenshot, full, map_name, search_size)
        except ValueError:
            pass
    raise ValueError("No match")


def _locate(screenshot, full, map_name, search_size):
    map_points, index = _get_map_features(full, map_name, search_size)
    keypoints, descriptors = cv2.SIFT_create().detectAndCompute(
        cv2.cvtColor(screenshot, cv2.COLOR_BGR2GRAY), None)
    pairs = index.knnMatch(descriptors, k=2) if len(keypoints) >= MIN_MATCHES else []
    good = [m for m, n in pairs if m.distance < 0.75 * n.distance]
    if len(good) < MIN_MATCHES:
        raise ValueError("No match")

    src = _points(keypoints)[[m.queryIdx for m in good]]
    dst = map_points[[m.trainIdx for m in good]]
    matrix, inliers = cv2.estimateAffinePartial2D(
        src, dst, method=cv2.RANSAC, ransacReprojThreshold=4, maxIters=5000, confidence=0.999)
    if matrix is None or inliers.sum() < MIN_MATCHES:
        raise ValueError("No match")
    # A rotated or absurdly zoomed result is a false match
    if matrix[0, 0] < 0.05 or abs(matrix[1, 0]) > 0.02 * matrix[0, 0]:
        raise ValueError("No match")

    src, dst = src[inliers.ravel() > 0], dst[inliers.ravel() > 0]
    src_mean, dst_mean = src.mean(axis=0), dst.mean(axis=0)
    scale = ((src - src_mean) * (dst - dst_mean)).sum() / ((src - src_mean) ** 2).sum()
    return scale, dst_mean - scale * src_mean


def _place(image, scale, offset, size, interpolation):
    """Draws image on an empty canvas, scaled and moved with sub-pixel precision"""
    shift = scale * 0.5 - 0.5
    matrix = np.float64([[scale, 0, offset[0] + shift], [0, scale, offset[1] + shift]])
    return cv2.warpAffine(image, matrix, size, flags=interpolation, borderMode=cv2.BORDER_REPLICATE)


def _map_detail(screenshot, full, scale, offset):
    """Zoomed out, the screenshot is blurrier than the map. Returns the fine detail it is missing,
    and how much of it to add: 0 on icons and lines, which are not part of the map."""
    h, w = screenshot.shape[:2]
    # The map as blurry as the screenshot; what the blur removed is the missing detail
    soft = cv2.GaussianBlur(full, (0, 0), scale * 0.45)
    shift = scale * 0.5 - 0.5
    matrix = np.float64([[scale, 0, offset[0] + shift], [0, scale, offset[1] + shift]])
    same_area = cv2.warpAffine(soft, matrix, (w, h), flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP)

    # The game shows the map in slightly different colors: fit those, ignoring icons and lines
    x, y = (cv2.cvtColor(i, cv2.COLOR_BGR2GRAY).astype(np.float32) for i in (same_area, screenshot))
    use = np.ones((h, w), bool)
    for _ in range(3):
        gain, bias = np.polyfit(x[use][::7], y[use][::7], 1)
        difference = np.abs(x * gain + bias - y)
        use = difference < max(2 * np.median(difference), 4)

    limit = max(3 * np.median(difference), 16)
    amount = cv2.erode(np.clip(2 - difference / limit, 0, 1), np.ones((3, 3), np.uint8))
    return (full.astype(np.float32) - soft) * float(np.clip(gain, 0, 1.5)), amount


def overlay_images(image_data, zoomed_in_image, map_name, mode="speed"):
    full = _get_full_minimap(image_data, map_name)
    scale, offset = locate(zoomed_in_image, full, map_name)
    high_quality = mode == "quality"

    # High quality enlarges the map (up to 2x) so a zoomed-in screenshot keeps all its pixels
    canvas_scale = min(max(1 / scale, 1.0), 2.0) if high_quality else 0.8
    size = tuple(round(side * canvas_scale) for side in full.shape[1::-1])
    interpolation = cv2.INTER_CUBIC if high_quality else cv2.INTER_LINEAR
    canvas = full.copy() if canvas_scale == 1 else cv2.resize(full, size, interpolation=interpolation)

    # Only touch the part of the canvas that the screenshot covers
    height, width = zoomed_in_image.shape[:2]
    left, top = np.maximum(np.ceil(offset * canvas_scale), 0).astype(int)
    right, bottom = np.minimum(
        np.floor((offset + scale * np.array([width, height])) * canvas_scale), size).astype(int)
    if right <= left or bottom <= top:
        raise ValueError("No match")
    area = (int(right - left), int(bottom - top))
    draw_scale, draw_offset = scale * canvas_scale, offset * canvas_scale - (left, top)

    source = zoomed_in_image
    if draw_scale < 1:  # shrink properly first, warping alone would skip pixels
        source = cv2.resize(source, (round(width * draw_scale), round(height * draw_scale)),
                            interpolation=cv2.INTER_AREA)
        draw_scale = draw_scale * width / source.shape[1]
    patch = _place(source, draw_scale, draw_offset, area, interpolation)

    if high_quality and scale > 1.2:
        detail, amount = _map_detail(zoomed_in_image, full, scale, offset)
        amount = _place(amount, draw_scale, draw_offset, area, cv2.INTER_LINEAR)[..., None]
        patch = np.clip(patch + detail[top:bottom, left:right] * amount, 0, 255).astype(np.uint8)
    canvas[top:bottom, left:right] = patch

    params = [cv2.IMWRITE_JPEG_QUALITY, 95]
    if high_quality:  # full color resolution keeps thin colored lines and icons crisp
        params += [cv2.IMWRITE_JPEG_SAMPLING_FACTOR, cv2.IMWRITE_JPEG_SAMPLING_FACTOR_444]
    return cv2.imencode(".jpg", canvas, params)[1].tobytes()


def capture_screenshot():
    from config import get_map_coordinates, is_map_configured

    screenshot = pyautogui.screenshot()
    screenshot_cv = np.array(screenshot)
    screenshot_cv = cv2.cvtColor(screenshot_cv, cv2.COLOR_RGB2BGR)

    map_coords = get_map_coordinates()

    # If coordinates are not set, fall back to resolution-based coordinates
    if not is_map_configured():
        screen_width, screen_height = pyautogui.size()
        game_resolution = (screen_width, screen_height)
        coordinates = {
            "2560x1440": {"mapCoordinates": [1001, 136, 2278, 1412]},
            "1920x1080": {"mapCoordinates": [751, 102, 1708, 1059]},
            "1920x1200": {"mapCoordinates": [728, 113, 1791, 1177]},
            "2560x1080": {"mapCoordinates": [1071, 102, 2028, 1059]},
            "2560x1600": {"mapCoordinates": [970, 151, 2389, 1569]},
            "2880x1620": {"mapCoordinates": [1127, 153, 2563, 1589]},
            "3439x1439": {"mapCoordinates": [1441, 136, 2718, 1412]},
            "3440x1440": {"mapCoordinates": [747, 136, 3412, 1412]},
            "3840x2160": {"mapCoordinates": [1502, 204, 3417, 2119]},
        }

        current_resolution = f"{game_resolution[0]}x{game_resolution[1]}"
        if current_resolution in coordinates:
            map_coordinates = coordinates[current_resolution]["mapCoordinates"]
            return screenshot_cv[
                map_coordinates[1]:map_coordinates[3],
                map_coordinates[0]:map_coordinates[2]
            ]
        else:
            raise ValueError("Screenshot failed: set the minimap region first.")

    return screenshot_cv[
        map_coords["top"]:map_coords["bottom"],
        map_coords["left"]:map_coords["right"]
    ]