extends Node3D
# First native integration test, not the finished game. Geometry is extracted
# from the original HILLBOMB build; no replacement city meshes are generated.
var vehicle: CharacterBody3D
var follow_camera: Camera3D
var gas := 0.0
var steer := 0.0
var speed := 0.0
var speed_label: Label
var spawn := Vector3.ZERO
var test_mode := false
var test_elapsed := 0.0

func _ready() -> void:
	test_mode = "--native-smoke" in OS.get_cmdline_user_args()
	var meta = JSON.parse_string(FileAccess.get_file_as_string("res://city.json"))
	if not meta is Dictionary:
		push_error("Missing original city metadata")
		get_tree().quit(2)
		return
	var car_resource = load("res://car.glb")
	if not car_resource is PackedScene or not meta.get("files", []) is Array or meta.get("files", []).is_empty():
		push_error("Original GLB scene imports missing")
		get_tree().quit(3)
		return
	var city := Node3D.new()
	city.name = "OriginalCityTiles"
	add_child(city)
	var count := 0
	for file in meta["files"]:
		var tile_resource = load("res://" + str(file))
		if not tile_resource is PackedScene:
			push_error("Failed original city tile: " + str(file))
			get_tree().quit(3)
			return
		var tile = tile_resource.instantiate()
		city.add_child(tile)
		count += _add_city_collision(tile)
		print("NATIVE_TILE_IMPORTED ", file)
	if count < 10:
		push_error("Insufficient original city mesh count")
		get_tree().quit(4)
		return
	var environment := Environment.new()
	environment.background_mode = Environment.BG_SKY
	var sky := Sky.new()
	sky.sky_material = ProceduralSkyMaterial.new()
	environment.sky = sky
	environment.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	environment.ambient_light_color = Color(0.82, 0.89, 1.0)
	environment.ambient_light_energy = 0.65
	var world_env := WorldEnvironment.new()
	world_env.environment = environment
	add_child(world_env)
	var sun := DirectionalLight3D.new()
	sun.rotation_degrees = Vector3(-42, -35, 0)
	sun.light_energy = 1.4
	add_child(sun)
	vehicle = CharacterBody3D.new()
	vehicle.name = "NativeVehicle"
	var shape := CollisionShape3D.new()
	var box := BoxShape3D.new()
	box.size = Vector3(1.7, 0.8, 3.9)
	shape.shape = box
	shape.position.y = 0.65
	vehicle.add_child(shape)
	vehicle.add_child(car_resource.instantiate())
	add_child(vehicle)
	spawn = Vector3(0, float(meta["spawnY"])+1.2, 0)
	vehicle.position = spawn
	vehicle.rotation.y = float(meta.get("spawnYaw", 0.0))
	follow_camera = Camera3D.new()
	follow_camera.fov = 70
	follow_camera.far = 1500
	add_child(follow_camera)
	follow_camera.current = true
	follow_camera.position = spawn + Vector3(0, 3, 7)
	follow_camera.look_at(spawn + Vector3(0, 1, 0))
	_ui()
	print("NATIVE_ORIGINAL_CITY_IMPORTED meshes=", count)
	if test_mode:
		print("NATIVE_ENGINE_READY")

func _add_city_collision(n: Node) -> int:
	var count := 0
	if n is MeshInstance3D and n.mesh != null:
		# This initial district import intentionally retains source geometry.
		# Large-scale collision batching/LOD is a separate task.
		n.create_trimesh_collision()
		count += 1
	for child in n.get_children():
		if not child is StaticBody3D:
			count += _add_city_collision(child)
	return count

func _ui() -> void:
	var layer := CanvasLayer.new()
	add_child(layer)
	var ui := Control.new()
	ui.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	layer.add_child(ui)
	speed_label = Label.new()
	speed_label.position = Vector2(18,18)
	ui.add_child(speed_label)
	var buttons := HBoxContainer.new()
	buttons.set_anchors_and_offsets_preset(Control.PRESET_BOTTOM_WIDE)
	buttons.offset_top = -76
	buttons.offset_bottom = -12
	buttons.offset_left = 22
	buttons.offset_right = -22
	ui.add_child(buttons)
	for key in ["LINKS","RECHTS","BREMSE","GAS"]:
		var button := Button.new()
		button.text = key
		button.custom_minimum_size = Vector2(100,60)
		button.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		button.button_down.connect(_control.bind(key,true))
		button.button_up.connect(_control.bind(key,false))
		buttons.add_child(button)

func _control(key: String, down: bool) -> void:
	match key:
		"LINKS": steer = -1.0 if down else 0.0
		"RECHTS": steer = 1.0 if down else 0.0
		"GAS": gas = 1.0 if down else 0.0
		"BREMSE": gas = -1.0 if down else 0.0

func _physics_process(delta: float) -> void:
	if not is_instance_valid(vehicle):
		return
	if test_mode:
		test_elapsed += delta
		gas = 1.0 if test_elapsed > 1.5 else 0.0
	var drive := gas
	var turn := steer
	if Input.is_physical_key_pressed(KEY_W): drive = 1.0
	if Input.is_physical_key_pressed(KEY_S): drive = -1.0
	if Input.is_physical_key_pressed(KEY_A): turn = -1.0
	if Input.is_physical_key_pressed(KEY_D): turn = 1.0
	speed = clampf(speed + drive * 7.0 * delta, -7.0, 25.0)
	if is_zero_approx(drive): speed = move_toward(speed, 0.0, delta * 2.0)
	vehicle.rotate_y(-turn * clampf(speed/4.0,-1.2,1.2) * delta)
	var forward := -vehicle.global_transform.basis.z
	vehicle.velocity.x = forward.x * speed
	vehicle.velocity.z = forward.z * speed
	vehicle.velocity.y -= 9.8 * delta
	vehicle.move_and_slide()
	if vehicle.position.y < spawn.y - 30.0:
		vehicle.position = spawn
		vehicle.velocity = Vector3.ZERO
		speed = 0.0
	var target := vehicle.position + vehicle.global_transform.basis.z * 7.0 + Vector3(0,3.8,0)
	follow_camera.position = follow_camera.position.lerp(target, minf(delta*6.0,1.0))
	follow_camera.look_at(vehicle.position + Vector3(0,1,0))
	speed_label.text = "%d km/h" % roundi(absf(speed)*3.6)
	if test_mode and test_elapsed > 5.0:
		var displacement := Vector2(vehicle.position.x,vehicle.position.z).length()
		if displacement < 0.5:
			push_error("Native movement failed")
			get_tree().quit(5)
		else:
			print("NATIVE_DRIVE_VERIFIED meters=",displacement)
			get_tree().quit()
