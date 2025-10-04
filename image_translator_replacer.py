import os
from google.cloud import vision, translate_v2 as translate
from PIL import Image, ImageDraw, ImageFont
import html

CREDENTIALS_PATH = "./google_credentials.json"

vision_client = vision.ImageAnnotatorClient.from_service_account_json(CREDENTIALS_PATH)
translate_client = translate.Client.from_service_account_json(CREDENTIALS_PATH)

SUPPORTED_FORMATS = (".png", ".jpg", ".jpeg", ".webp")

def translate_text(text, target_language="en"):
    """translate the extracted text to the target language"""
    translated_text = translate_client.translate(text, target_language=target_language)["translatedText"]
    return html.unescape(translated_text)

def detect_text_in_image(image_path):
    """detect text from the image using google vision api"""
    with open(image_path, "rb") as image_file:
        content = image_file.read()
    
    image = vision.Image(content=content)
    response = vision_client.text_detection(image=image)
    texts = response.text_annotations
    
    if texts:
        return texts[0].description, texts[1:]  # full text and bounding boxes of each word
    
    return None, []

import textwrap

def overlay_translated_text(
    image_path, 
    groups, 
    output_path, 
    font_size, 
    min_font_size, 
    min_box_width=100, 
    line_spacing=5, 
    text_bg_opacity=200
):
    """
    overlay translated text onto the image
    """
    image = Image.open(image_path).convert("RGBA")  # convert to RGBA for transparency support
    draw = ImageDraw.Draw(image)
    image_width, image_height = image.size

    # font setup with configurable font size
    try:
        font = ImageFont.truetype(font_path, size=font_size)
    except IOError:
        font = ImageFont.load_default()

    # calculate positions and dimensions for all text blocks
    text_blocks = []
    for translated_text, vertices in groups:
        # bounding box as a rectangle based on vertices
        min_x = min(vertex[0] for vertex in vertices)
        min_y = min(vertex[1] for vertex in vertices)
        max_x = max(vertex[0] for vertex in vertices)
        max_y = max(vertex[1] for vertex in vertices)

        # center point of original text box
        center_x = (min_x + max_x) // 2
        center_y = (min_y + max_y) // 2

        # width and height of the bounding box
        box_width = max_x - min_x
        box_height = max_y - min_y

        if box_width < min_box_width:
            box_width = min_box_width

        current_font = font
        while True:
            # estimate average char width
            text_bbox = draw.textbbox((0, 0), translated_text, font=current_font)
            text_width_one_line = text_bbox[2] - text_bbox[0]
            num_chars = max(1, len(translated_text))
            avg_char_width = text_width_one_line / num_chars

            # box width to max chars
            max_chars_per_line = int(box_width // avg_char_width) if avg_char_width > 0 else len(translated_text)

            # wrap text without splitting words
            wrapper = textwrap.TextWrapper(
                width=max_chars_per_line,
                break_long_words=False,
                break_on_hyphens=False
            )
            wrapped_lines = wrapper.wrap(translated_text)

            # total height needed
            total_text_height = 0
            line_heights = []
            max_line_width = 0
            for line in wrapped_lines:
                line_bbox = draw.textbbox((0, 0), line, font=current_font)
                line_height = line_bbox[3] - line_bbox[1]
                line_width = line_bbox[2] - line_bbox[0]
                line_heights.append(line_height)
                total_text_height += line_height + line_spacing
                max_line_width = max(max_line_width, line_width)

            if wrapped_lines:
                total_text_height -= line_spacing

            # box position centered on original text
            box_left = center_x - (max_line_width // 2)
            box_top = center_y - (total_text_height // 2)

            # keep text within image bounds
            box_left = max(2, min(box_left, image_width - max_line_width - 2))
            box_top = max(2, min(box_top, image_height - total_text_height - 2))

            # check to see if text fits with current font size
            if total_text_height <= box_height and max_line_width <= box_width:
                break

            # reduce font size if text doesn't fit
            if current_font.size <= min_font_size:
                break
            current_font = ImageFont.truetype(font_path, size=current_font.size - 1)

        text_blocks.append({
            'lines': wrapped_lines,
            'box_left': box_left,
            'box_top': box_top,
            'max_line_width': max_line_width,
            'total_text_height': total_text_height,
            'line_heights': line_heights,
            'font': current_font,
            'center_x': center_x
        })

    # draw text backgrounds
    for block in text_blocks:
        text_bg = Image.new("RGBA", (block['max_line_width'] + 4, block['total_text_height'] + 4), 
                           (255, 255, 255, text_bg_opacity))
        image.paste(text_bg, (block['box_left'] - 2, block['box_top'] - 2), text_bg)

    # draw text
    for block in text_blocks:
        current_y = block['box_top']
        for i, line in enumerate(block['lines']):
            line_bbox = draw.textbbox((0, 0), line, font=block['font'])
            line_width = line_bbox[2] - line_bbox[0]
            line_height = block['line_heights'][i]

            line_x = block['center_x'] - (line_width // 2)
            line_x = max(2, min(line_x, image_width - line_width - 2))

            draw.text((line_x, current_y), line, fill="black", font=block['font'])
            current_y += line_height + line_spacing

    image = image.convert("RGB")  # convert back to RGB if saving as non-transparent format
    image.save(output_path)



import math

def calculate_distance(point1, point2):
    return math.sqrt((point1[0] - point2[0])**2 + (point1[1] - point2[1])**2)

def grouping_bounding_boxes(full_text, bounding_boxes, distance_threshold):
    
    # create initial groups based on bounding boxes
    initial_groups = []
    box_pointer = 0
    
    while box_pointer < len(bounding_boxes):
        box = bounding_boxes[box_pointer]
        vertices = [(vertex.x, vertex.y) for vertex in box.bounding_poly.vertices]
        initial_groups.append([box.description, vertices])
        box_pointer += 1

    # sort groups from right to left based on x-coordinate
    initial_groups.sort(key=lambda x: -max(v[0] for v in x[1]))  # sort right to left

    # merge groups into vertical columns
    merged_groups = []
    current_group_text = []
    current_group_vertices = []
    
    def get_box_center(vertices):
        """get center coordinates of a bounding box"""
        center_x = sum(v[0] for v in vertices) / len(vertices)
        center_y = sum(v[1] for v in vertices) / len(vertices)
        return center_x, center_y

    def get_box_width(vertices):
        """get width of a bounding box"""
        return max(v[0] for v in vertices) - min(v[0] for v in vertices)

    for i, (text, vertices) in enumerate(initial_groups):
        current_center_x, current_center_y = get_box_center(vertices)
        current_width = get_box_width(vertices)
        
        if current_group_text:
            last_center_x, last_center_y = get_box_center(current_group_vertices)
            last_width = get_box_width(current_group_vertices)
            
            # check if boxes are in the same vertical column
            horizontal_distance = abs(current_center_x - last_center_x)
            avg_width = (current_width + last_width) / 2
            
            # boxes are roughly in the same vertical column
            if horizontal_distance <= avg_width * 1.5 or horizontal_distance <= distance_threshold * 0.2:
                current_group_text.append(text)
                current_group_vertices.extend(vertices)
            else:
                if current_group_text:
                    merged_groups.append(["\n".join(current_group_text), 
                                       find_bounding_rectangle(current_group_vertices)])
                current_group_text = [text]
                current_group_vertices = vertices
        else:
            current_group_text = [text]
            current_group_vertices = vertices

    # add the last group
    if current_group_text:
        merged_groups.append(["\n".join(current_group_text), 
                            find_bounding_rectangle(current_group_vertices)])

    # sort final groups from right to left
    merged_groups.sort(key=lambda x: -max(v[0] for v in x[1]))
    
    return merged_groups

def find_bounding_rectangle(points):
    if not points:
        return []
        
    min_x = min(point[0] for point in points)
    max_x = max(point[0] for point in points)
    min_y = min(point[1] for point in points)
    max_y = max(point[1] for point in points)

    return [
        (min_x, min_y),  # bottom left
        (max_x, min_y),  # bottom right
        (max_x, max_y),  # top right
        (min_x, max_y),  # top left
    ]

def process_folder(input_folder, output_folder, font_size, min_font_size, target_language="en"):
    """process each image in the input folder, translate, and save to output folder"""
    if not os.path.exists(output_folder):
        os.makedirs(output_folder)

    for filename in os.listdir(input_folder):
        if filename.lower().endswith(SUPPORTED_FORMATS):
            image_path = os.path.join(input_folder, filename)
            output_path = os.path.join(output_folder, filename)
            
            # detect text in image
            full_text, bounding_boxes = detect_text_in_image(image_path)

            if full_text is None:
                print(f"No text detected in {filename}. Skipping.")
                continue
            
            groups = grouping_bounding_boxes(full_text, bounding_boxes, 500)

            #print("Groups", groups)

            # translate each detected text segment
            for group in groups:
                group[0] = translate_text(group[0])
            
            # overlay the translated text
            overlay_translated_text(image_path, groups, output_path, font_size=font_size, min_font_size=min_font_size)
            print(f"Translated image saved as {output_path}")

import sys


input_folder = input("Enter input folder directory: ")
output_folder = input_folder + "_translated"

default_font = False
font_path = "" if default_font else "./dejavu-sans/DejaVuSans-Bold.ttf"
process_folder(input_folder, output_folder, font_size=35, min_font_size=35,target_language='en')  # adjust font size here
