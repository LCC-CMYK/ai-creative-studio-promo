import bpy, sys
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.resolution_x, sc.render.resolution_y = 1920, 1080
sc.render.resolution_percentage = 100
sc.render.engine = "BLENDER_EEVEE"
bpy.ops.mesh.primitive_cube_add()
cam = bpy.data.objects.new("c", bpy.data.cameras.new("c"))
bpy.context.scene.collection.objects.link(cam); sc.camera = cam
cam.location = (0,-5,0); cam.rotation_euler = (1.5708,0,0)
l = bpy.data.objects.new("l",bpy.data.lights.new("l","SUN"))
bpy.context.scene.collection.objects.link(l); l.data.energy=2
sc.render.filepath = "//simple_test.png"
bpy.ops.render.render(write_still=True)
print("SIMPLE_OK")
