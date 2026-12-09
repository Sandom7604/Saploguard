def moisture_data(data):
    if not isinstance(data, dict):
        return None

    value = data.get("moisture")
    if type(value) is not int or not 0 <= value <= 1023:
        return None

    
    return {"moisture_raw": value}


def light_data(data):
    if not isinstance(data, dict):
        return None

    value = data.get("light")
    if type(value) is not int or not 0 <= value <= 1023:
        return None

    
    return {"light_raw": value}
