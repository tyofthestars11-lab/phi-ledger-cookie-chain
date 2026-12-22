# Unreal Engine 5 material setup

1. Install Unreal Engine 5 from Epic Games Launcher.
2. Copy `KerrNewmanGolden.usf` into a shader folder added through
   `Project Settings > Platforms > Windows > Shader Permutations` or into
   `Engine/Shaders/Private/` for a local engine.
3. Add the shader folder to `Config/DefaultEngine.ini`:

   ```ini
   [/Script/Engine.RendererSettings]
   +ShaderDirectoryMappings=(Directory="<Project>/Shaders")
   ```

4. Create a Material, add a `Custom` node, and call:
   `UA_KerrNewmanGolden(UV, Time)`
   with a `TextureCoordinate` node for `UV` and a `Time` node for `Time`.
5. Connect the `RGB` output to `Emissive Color`.

Golden angle 137.507764 deg rung 10.231836 drives Vogel attention.
M87* shadow 42 uas rung 7.767202 anchors the shadow radius.
Source rung 15.000000 and TON 618 law rung 55.000000 are declared constants.
This file is not compiled or checked by the installer. Check it in your UE5
editor.
