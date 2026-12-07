import streamlit as st
from PIL import Image, ImageDraw
from streamlit_image_coordinates import streamlit_image_coordinates


def pixel_to_data(point, origin, x_reference, y_reference):
    px, py = point
    x0, y0 = origin
    xx, xy = x_reference["pixel"]
    yx, yy = y_reference["pixel"]

    dx_x = xx - x0
    dx_y = xy - y0
    dy_x = yx - x0
    dy_y = yy - y0

    determinant = dx_x * dy_y - dy_x * dx_y

    if abs(determinant) < 1e-9:
        return None

    point_x = px - x0
    point_y = py - y0

    x_fraction = (point_x * dy_y - point_y * dy_x) / determinant
    y_fraction = (dx_x * point_y - dx_y * point_x) / determinant

    x_value = x_fraction * x_reference["value"]
    y_value = y_fraction * y_reference["value"]

    return x_value, y_value


st.set_page_config(page_title="Plot Digitizer", layout="wide")
st.title("Plot Digitizer")
st.write("Upload a graph, calibrate its axes, then click data points.")

uploaded_file = st.file_uploader(
    "Choose a graph image",
    type=["png", "jpg", "jpeg", "gif", "tif", "tiff"]
)

if uploaded_file is None:
    st.info("Please upload an image.")
else:
    image_id = f"{uploaded_file.name}_{uploaded_file.size}"

    if st.session_state.get("image_id") != image_id:
        st.session_state.image_id = image_id
        st.session_state.origin = None
        st.session_state.x_reference = None
        st.session_state.y_reference = None
        st.session_state.datasets = {"Dataset 1": []}
        st.session_state.active_dataset = "Dataset 1"
        st.session_state.data_points = st.session_state.datasets["Dataset 1"]
        st.session_state.last_click_time = None

    uploaded_file.seek(0)
    image = Image.open(uploaded_file).convert("RGB")

    new_dataset_name = st.text_input("New dataset name", key="new_dataset_name")
    if st.button("Add dataset"):
        dataset_name = new_dataset_name.strip()
        if not dataset_name:
            st.warning("Enter a name for the dataset.")
        elif dataset_name in st.session_state.datasets:
            st.warning("That dataset name already exists.")
        else:
            st.session_state.datasets[dataset_name] = []
            st.session_state.active_dataset = dataset_name

    dataset_names = list(st.session_state.datasets.keys())
    active_index = dataset_names.index(st.session_state.active_dataset)
    selected_dataset = st.selectbox(
        "Choose a dataset",
        dataset_names,
        index=active_index,
    )
    st.session_state.active_dataset = selected_dataset
    st.session_state.data_points = st.session_state.datasets[selected_dataset]

    if len(dataset_names) > 1:
        if st.button("Delete selected dataset", key=f"delete_{image_id}"):
            del st.session_state.datasets[selected_dataset]
            st.session_state.active_dataset = next(iter(st.session_state.datasets))
            st.session_state.data_points = st.session_state.datasets[
                st.session_state.active_dataset
            ]
            st.rerun()

    x_value = st.number_input(
        "Known x value for the x-axis reference point",
        value=5.0
    )
    y_value = st.number_input(
        "Known y value for the y-axis reference point",
        value=2.0
    )

    x_label = st.text_input("X-axis label", value="Temperature (°C)")
    y_label = st.text_input("Y-axis label", value="Wind Speed (m s^-1)")
    mode = st.radio(
        "Choose what you are setting, then click that point on the image:",
        [
            "Set origin (0, 0)",
            "Set x-axis reference point",
            "Set y-axis reference point",
            "Add a data point"
        ]
    )

    display_image = image.copy()
    draw = ImageDraw.Draw(display_image)

    for pixel, x, y in st.session_state.data_points:
        px, py = pixel
        radius = 10
        draw.ellipse(
            (px - radius, py - radius, px + radius, py + radius),
            outline="red",
            width=4
        )

    clicked = streamlit_image_coordinates(
        display_image,
        key=f"plot_{image_id}"
    )
    if clicked is not None:
        click_time = clicked.get("unix_time")

        if click_time != st.session_state.last_click_time:
            st.session_state.last_click_time = click_time
            pixel = (clicked["x"], clicked["y"])

            if mode == "Set origin (0, 0)":
                st.session_state.origin = pixel

            elif mode == "Set x-axis reference point":
                st.session_state.x_reference = {
                    "pixel": pixel,
                    "value": x_value
                }

            elif mode == "Set y-axis reference point":
                st.session_state.y_reference = {
                    "pixel": pixel,
                    "value": y_value
                }

            elif mode == "Add a data point":
                if (
                    st.session_state.origin is not None
                    and st.session_state.x_reference is not None
                    and st.session_state.y_reference is not None
                ):
                    result = pixel_to_data(
                        pixel,
                        st.session_state.origin,
                        st.session_state.x_reference,
                        st.session_state.y_reference
                    )

                    if result is not None:

                        st.session_state.data_points.append((pixel, result[0], result[1]))
                        st.rerun()
    st.subheader("Calibration points")
    st.write("Origin pixel:", st.session_state.origin)
    st.write("X-axis reference:", st.session_state.x_reference)
    st.write("Y-axis reference:", st.session_state.y_reference)

    if st.session_state.data_points:
        st.subheader(f"Digitized points: {selected_dataset}")
        st.dataframe(
            [{x_label: x, y_label: y} for _, x, y in st.session_state.data_points],
            use_container_width=True,
        )
        if st.button("Remove last point", key=f"remove_last_{image_id}_{selected_dataset}"):
            st.session_state.data_points.pop()
            st.rerun()

        csv_text = f"{x_label},{y_label}\n" + "\n".join(
            f"{x},{y}" for _, x, y in st.session_state.data_points
        )
        st.download_button(
            "Download CSV",
            data=csv_text,
            file_name="digitized_points.csv",
            mime="text/csv",
        )
