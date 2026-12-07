import { DndContext, type DragEndEvent } from "@dnd-kit/core";
import { arrayMove, SortableContext } from "@dnd-kit/sortable";
import { Box, Button, Icon } from "@mui/material";
import { type ChangeEvent, useEffect, useState } from "react";
import Resizer from "react-image-file-resizer";
import { useInfo } from "../api/hooks";
import { DraggableImage } from "./DraggableImage";

interface ImageChooserProps {
  onImageChange: (items: string[]) => void;
  src: string[] | undefined | null;
}

export function ImageChooser(props: ImageChooserProps) {
  const { info } = useInfo();
  const [imgs, setImgs] = useState<string[]>(props.src ?? []);
  // @ts-expect-error https://github.com/onurzorluer/react-image-file-resizer/issues/68
  const resizer: typeof Resizer = Resizer.default || Resizer;

  // Call onImageChange if needed
  useEffect(() => {
    props.onImageChange(imgs);
  }, [imgs, props.onImageChange]);

  // Image move
  function handleDragEnd(event: DragEndEvent) {
    const { active, over } = event;

    if (!over || active.id === over.id) return;

    setImgs((items) => {
      const oldIndex = items.indexOf(active.id as string);
      const newIndex = items.indexOf(over.id as string);
      return arrayMove(items, oldIndex, newIndex);
    });
  }

  // New image (Result of filepicker, resize image and handle it)
  function handleFilePicker(e: ChangeEvent<HTMLInputElement>): void {
    const { files } = e.target;

    // New image, resize it and let the parent knows that it is there
    if (files != null && files.length > 0) {
      resizer.imageFileResizer(
        files[0],
        info?.image_max_dim ?? 800,
        info?.image_max_dim ?? 800,
        "WEBP",
        90,
        0,
        (uri) => {
          if (imgs.indexOf(uri as string) === -1) setImgs((imgs) => imgs.concat(uri as string));
        },
      );
    }
    e.target.value = "";
  }

  // Remove image
  function handleDeleteImage(filename: string) {
    setImgs((items) => items.filter((i) => i !== filename));
  }

  return (
    <DndContext onDragEnd={handleDragEnd}>
      <Box>
        <SortableContext items={imgs}>
          {imgs.map((filename) => (
            <DraggableImage key={filename} filename={filename} onRemove={handleDeleteImage} />
          ))}
        </SortableContext>
      </Box>
      <Button component="label" startIcon={<Icon>add</Icon>}>
        Ajouter une image
        <input
          type="file"
          onChange={(e) => handleFilePicker(e)}
          accept="image/*,android14/force-camera-workaround"
          hidden
        />
      </Button>
    </DndContext>
  );
}
